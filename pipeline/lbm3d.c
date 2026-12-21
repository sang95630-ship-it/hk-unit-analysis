// D3Q19 BGK + Smagorinsky, fused pull stream-collide, SoA floats, OpenMP.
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
int main(int argc,char**argv){
 if(argc<12){fprintf(stderr,"usage NX NY NZ STEPS AVG mask out u0 tau0 z0cells hrefcells\n");return 2;}
 int NX=atoi(argv[1]),NY=atoi(argv[2]),NZ=atoi(argv[3]),STEPS=atoi(argv[4]),AVG=atoi(argv[5]);
 float u0=atof(argv[8]),tau0=atof(argv[9]),z0=atof(argv[10]),href=atof(argv[11]),Cs=0.16f;
 for(int k=0;k<19;k++){w[k]=k==0?1.f/3:(k<7?1.f/18:1.f/36);for(int j=0;j<19;j++){if(cx[j]==-cx[k]&&cy[j]==-cy[k]&&cz[j]==-cz[k])op[k]=j;if(cx[j]==cx[k]&&cy[j]==cy[k]&&cz[j]==-cz[k])mz[k]=j;}}
 size_t N=(size_t)NX*NY*NZ;unsigned char*s=malloc(N);FILE*fm=fopen(argv[6],"rb");if(fread(s,1,N,fm)!=N){fprintf(stderr,"mask size\n");return 3;}fclose(fm);
 float*uin=malloc(NZ*4);for(int z=0;z<NZ;z++){float h=z+.5f;uin[z]=h>z0?u0*logf(h/z0)/logf(href/z0):0;if(uin[z]<0)uin[z]=0;}
 float*f=malloc(N*19*4),*g=malloc(N*19*4);double*A=calloc(N*3,8);
 float feqin[256][19];
 for(int z=0;z<NZ;z++){float u=uin[z];for(int k=0;k<19;k++){float cu=3*cx[k]*u;feqin[z][k]=w[k]*(1+cu+.5f*cu*cu-1.5f*u*u);}}
 for(size_t i=0;i<N;i++){int z=i/((size_t)NX*NY);for(int k=0;k<19;k++)f[k*N+i]=s[i]?0:feqin[z][k];}
 #define ID(x,y,z) (((size_t)(z)*NY+(y))*NX+(x))
long off[19];for(int k=0;k<19;k++)off[k]=-((long)cx[k]+(long)cy[k]*NX+(long)cz[k]*NX*NY);
 double t0=omp_get_wtime();
 for(int t=0;t<STEPS;t++){
  int avg=t>=STEPS-AVG;
  #pragma omp parallel for schedule(static)
  for(int z=0;z<NZ;z++)for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){size_t i=ID(x,y,z);if(s[i])continue;float F[19];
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
  if(t%500==0||t==STEPS-1){double m=0;int bad=0;for(size_t i=0;i<N;i+=97){if(s[i])continue;float r=0;for(int k=0;k<19;k++)r+=f[k*N+i];if(!(r==r)||r<.2f||r>5){bad=1;break;}}
   fprintf(stderr,"t=%d %.1fs\n",t,omp_get_wtime()-t0);if(bad){fprintf(stderr,"NaN/unstable at %d\n",t);return 1;}}
 }
 FILE*fo=fopen(argv[7],"wb");for(size_t i=0;i<N;i++){float a[3];for(int c=0;c<3;c++)a[c]=A[i*3+c]/AVG/u0;fwrite(a,4,3,fo);}fclose(fo);
 fprintf(stderr,"done %.1fs  MLUPS %.1f\n",omp_get_wtime()-t0,(double)N*STEPS/(omp_get_wtime()-t0)/1e6);return 0;}
