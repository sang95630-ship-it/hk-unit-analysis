// D3Q19 BGK + Smagorinsky, fused pull stream-collide, SoA floats, OpenMP.
// Bulk cells (no solid neighbour) are updated 16 at a time with GCC vector types; near-wall and boundary cells use the scalar path. Same arithmetic.
// x: streamwise (inlet x<0 log profile, outlet zero-gradient), y: periodic, z: ground no-slip (bounce-back), top free-slip (specular).
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <omp.h>
static const int cx[19]={0,1,-1,0,0,0,0,1,-1,1,-1,1,-1,1,-1,0,0,0,0};
static const int cy[19]={0,0,0,1,-1,0,0,1,1,-1,-1,0,0,0,0,1,-1,1,-1};
static const int cz[19]={0,0,0,0,0,1,-1,0,0,0,0,1,1,-1,-1,1,1,-1,-1};
static int op[19],mz[19];static float w[19];
typedef float V __attribute__((vector_size(64)));typedef float VU __attribute__((vector_size(64),aligned(4),may_alias));
#ifdef __AVX512F__
#include <immintrin.h>
#define VSQRT(a) ((V)_mm512_sqrt_ps((__m512)(a)))
#define VSTREAM(p,v) _mm512_stream_ps((p),(__m512)(v))
#else
static inline V VSQRT(V a){V r;for(int i=0;i<16;i++)r[i]=sqrtf(a[i]);return r;}
#define VSTREAM(p,v) (*(V*)(p)=(v))
#endif
int main(int argc,char**argv){
 if(argc<12){fprintf(stderr,"usage NX NY NZ STEPS AVG mask out u0 tau0 z0cells hrefcells\n");return 2;}
 int NX=atoi(argv[1]),NY=atoi(argv[2]),NZ=atoi(argv[3]),STEPS=atoi(argv[4]),AVG=atoi(argv[5]);
 float u0=atof(argv[8]),tau0=atof(argv[9]),z0=atof(argv[10]),href=atof(argv[11]),Cs=0.16f;
 for(int k=0;k<19;k++){w[k]=k==0?1.f/3:(k<7?1.f/18:1.f/36);for(int j=0;j<19;j++){if(cx[j]==-cx[k]&&cy[j]==-cy[k]&&cz[j]==-cz[k])op[k]=j;if(cx[j]==cx[k]&&cy[j]==cy[k]&&cz[j]==-cz[k])mz[k]=j;}}
 size_t NC=(size_t)NX*NY*NZ,N=(NC+15)/16*16;/* padded so every direction shares the same alignment */unsigned char*s=calloc(N,1);FILE*fm=fopen(argv[6],"rb");if(fread(s,1,NC,fm)!=NC){fprintf(stderr,"mask size\n");return 3;}fclose(fm);
 float*uin=malloc(NZ*4);for(int z=0;z<NZ;z++){float h=z+.5f;uin[z]=h>z0?u0*logf(h/z0)/logf(href/z0):0;if(uin[z]<0)uin[z]=0;}
 float*f=aligned_alloc(64,N*19*4),*g=aligned_alloc(64,N*19*4);double*A=calloc(N*3,8);
 float feqin[256][19];
 for(int z=0;z<NZ;z++){float u=uin[z];for(int k=0;k<19;k++){float cu=3*cx[k]*u;feqin[z][k]=w[k]*(1+cu+.5f*cu*cu-1.5f*u*u);}}
 memset(f,0,N*19*4);memset(g,0,N*19*4);
 #pragma omp parallel for schedule(static)
 for(size_t i=0;i<NC;i++){int z=i/((size_t)NX*NY);for(int k=0;k<19;k++)f[k*N+i]=s[i]?0:feqin[z][k];}
 #define ID(x,y,z) (((size_t)(z)*NY+(y))*NX+(x))
long off[19];for(int k=0;k<19;k++)off[k]=-((long)cx[k]+(long)cy[k]*NX+(long)cz[k]*NX*NY);
 // bulk[i]=1 when cell i and its 18 neighbours are fluid and interior; nb[] = length test is done per 16-cell block
 unsigned char*bulk=calloc(N,1);
 #pragma omp parallel for schedule(static)
 for(int z=1;z<NZ-1;z++)for(int y=1;y<NY-1;y++)for(int x=1;x<NX-1;x++){size_t i=ID(x,y,z);if(s[i])continue;int b=1;for(int k=1;k<19;k++)if(s[i+off[k]]){b=0;break;}bulk[i]=b;}
 const V vt=(V){}+tau0,vt2=vt*tau0,vc=(V){}+18*Cs*Cs,one=(V){}+1.f,h15=(V){}+1.5f,h45=(V){}+4.5f,th=(V){}+3.f,hf=(V){}+.5f;
 const char*ck=getenv("LBM_CKPT");int t1=0;   // LBM_CKPT=<file>: save the state about every 5 minutes and resume from it after an interruption
 if(ck){FILE*fc=fopen(ck,"rb");long h[4];if(fc&&fread(h,8,4,fc)==4&&h[0]==(long)N&&h[1]==STEPS&&h[2]==AVG&&fread(f,4,N*19,fc)==N*19&&fread(A,8,N*3,fc)==N*3){t1=h[3];fprintf(stderr,"resume at %d\n",t1);}
  else if(fc){fprintf(stderr,"checkpoint does not match this run: remove it first\n");return 4;}if(fc)fclose(fc);}
 double t0=omp_get_wtime(),tc=t0;
 for(int t=t1;t<STEPS;t++){
  int avg=t>=STEPS-AVG;
  #pragma omp parallel for schedule(static)
  for(int z=0;z<NZ;z++)for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){size_t i=ID(x,y,z);
   if(i%16==0&&x+16<=NX){unsigned long long a_,b_;memcpy(&a_,bulk+i,8);memcpy(&b_,bulk+i+8,8);
    if((a_&b_)==0x0101010101010101ULL){V G[19],E[19];for(int k=0;k<19;k++)G[k]=*(const VU*)(f+k*N+i+off[k]);
     V r=G[0]+G[1]+G[2]+G[3]+G[4]+G[5]+G[6]+G[7]+G[8]+G[9]+G[10]+G[11]+G[12]+G[13]+G[14]+G[15]+G[16]+G[17]+G[18],ir=one/r;
     V ux=(G[1]-G[2]+G[7]-G[8]+G[9]-G[10]+G[11]-G[12]+G[13]-G[14])*ir,uy=(G[3]-G[4]+G[7]+G[8]-G[9]-G[10]+G[15]-G[16]+G[17]-G[18])*ir,uz=(G[5]-G[6]+G[11]+G[12]-G[13]-G[14]+G[15]+G[16]-G[17]-G[18])*ir;
     V c0=one-h15*(ux*ux+uy*uy+uz*uz),r0=r*w[0],r1=r*w[1],r2=r*w[7];E[0]=r0*c0;
     #define PR(a,b,R,U) {V q=(U),c=c0+h45*q*q,l=th*q;E[a]=(R)*(c+l);E[b]=(R)*(c-l);}
     PR(1,2,r1,ux)PR(3,4,r1,uy)PR(5,6,r1,uz)PR(7,10,r2,ux+uy)PR(9,8,r2,ux-uy)PR(11,14,r2,ux+uz)PR(13,12,r2,ux-uz)PR(15,18,r2,uy+uz)PR(17,16,r2,uy-uz)
     V n[19];for(int k=1;k<19;k++)n[k]=G[k]-E[k];
     V d1=n[7]+n[8]+n[9]+n[10],d2=n[11]+n[12]+n[13]+n[14],d3=n[15]+n[16]+n[17]+n[18],P0=n[1]+n[2]+d1+d2,P1=n[3]+n[4]+d1+d3,P2=n[5]+n[6]+d2+d3,P3=n[7]-n[8]-n[9]+n[10],P4=n[11]-n[12]-n[13]+n[14],P5=n[15]-n[16]-n[17]+n[18];
     V S2=P3*P3+P4*P4+P5*P5,Q=VSQRT(P0*P0+P1*P1+P2*P2+S2+S2),om=one/(hf*(vt+VSQRT(vt2+vc*Q*ir)));
     for(int k=0;k<19;k++)VSTREAM(g+k*N+i,G[k]+om*(E[k]-G[k]));
     if(avg)for(int q=0;q<16;q++){A[(i+q)*3]+=ux[q];A[(i+q)*3+1]+=uy[q];A[(i+q)*3+2]+=uz[q];}
     x+=15;continue;}}
   if(s[i])continue;float F[19];
   int inner=x>0&&x<NX-1&&y>0&&y<NY-1&&z>0&&z<NZ-1;
   if(inner){for(int k=0;k<19;k++){size_t j=i+off[k];F[k]=s[j]?f[op[k]*N+i]:f[k*N+j];}}
   else for(int k=0;k<19;k++){int sx=x-cx[k],sy=(y-cy[k]+NY)%NY,sz=z-cz[k];float v;
    if(sz<0){v=f[op[k]*N+i];}
    else if(sz>=NZ){int kk=mz[k];sz=z;if(sx<0)v=feqin[z][kk];else{if(sx>=NX)sx=NX-1;size_t j=ID(sx,sy,sz);v=s[j]?f[op[k]*N+i]:f[kk*N+j];}}
    else if(sx<0){v=feqin[z][k];}
    else{if(sx>=NX)sx=x;size_t j=ID(sx,sy,sz);v=s[j]?f[op[k]*N+i]:f[k*N+j];}
    F[k]=v;}
   float r=0,ux=0,uy=0,uz=0;for(int k=0;k<19;k++){r+=F[k];ux+=F[k]*cx[k];uy+=F[k]*cy[k];uz+=F[k]*cz[k];}ux/=r;uy/=r;uz/=r;
   if(x==0){ux=uin[z];uy=0;uz=0;}
   if(x==NX-1){r=1.f;}
   float usq=1.5f*(ux*ux+uy*uy+uz*uz),fe[19],P[6]={0};
   for(int k=0;k<19;k++){float cu=3*(cx[k]*ux+cy[k]*uy+cz[k]*uz);fe[k]=w[k]*r*(1+cu+.5f*cu*cu-usq);float n=F[k]-fe[k];
    P[0]+=cx[k]*cx[k]*n;P[1]+=cy[k]*cy[k]*n;P[2]+=cz[k]*cz[k]*n;P[3]+=cx[k]*cy[k]*n;P[4]+=cx[k]*cz[k]*n;P[5]+=cy[k]*cz[k]*n;}
   float Q=sqrtf(P[0]*P[0]+P[1]*P[1]+P[2]*P[2]+2*(P[3]*P[3]+P[4]*P[4]+P[5]*P[5]));float tau=.5f*(tau0+sqrtf(tau0*tau0+18*Cs*Cs*Q/r)),om=1/tau;
   if(x==0||x==NX-1)for(int k=0;k<19;k++)g[k*N+i]=fe[k];else for(int k=0;k<19;k++)g[k*N+i]=F[k]+om*(fe[k]-F[k]);
   if(avg){A[i*3]+=ux;A[i*3+1]+=uy;A[i*3+2]+=uz;}}
  float*tmp=f;f=g;g=tmp;
  if(ck&&t<STEPS-1&&omp_get_wtime()-tc>300){char p[4096];snprintf(p,4096,"%s.part",ck);FILE*fc=fopen(p,"wb");long h[4]={(long)N,STEPS,AVG,t+1};if(fc){int ok=fwrite(h,8,4,fc)==4&&fwrite(f,4,N*19,fc)==N*19&&fwrite(A,8,N*3,fc)==N*3;ok=(fclose(fc)==0)&&ok;if(ok)rename(p,ck);else remove(p);}tc=omp_get_wtime();}
  if(t%500==0||t==STEPS-1){double m=0;int bad=0;for(size_t i=0;i<NC;i+=97){if(s[i])continue;float r=0;for(int k=0;k<19;k++)r+=f[k*N+i];if(!(r==r)||r<.2f||r>5){bad=1;break;}}
   fprintf(stderr,"t=%d %.1fs\n",t,omp_get_wtime()-t0);if(bad){fprintf(stderr,"NaN/unstable at %d\n",t);return 1;}}
 }
 FILE*fo=fopen(argv[7],"wb");for(size_t i=0;i<NC;i++){float a[3];for(int c=0;c<3;c++)a[c]=A[i*3+c]/AVG/u0;fwrite(a,4,3,fo);}fclose(fo);
 if(ck)remove(ck);
 fprintf(stderr,"done %.1fs  MLUPS %.1f\n",omp_get_wtime()-t0,(double)NC*STEPS/(omp_get_wtime()-t0)/1e6);return 0;}
