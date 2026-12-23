// lbm3d_v2: D3Q27 cumulant LBM (all higher-order cumulants relaxed to equilibrium) + Smagorinsky LES + wall function + nested grids.
// Every level halves dx and dt (acoustic scaling), so the physical viscosity, inflow and lattice velocity are the same on every grid.
// Grid coupling: mass-conserving volumetric exchange (Rohde et al. 2006) with linear explosion (Chen et al. 2006).
// Wall function: wall-model stress imposed through the momentum exchange of the bounce-back links (iMEM, Asmuth et al. 2021); log law on the ground, Werner-Wengle on flat building faces.
// Populations are stored as deviations from the rest state. x: streamwise, y: periodic, z: up; top free-slip; outlet fixed pressure with a sponge.
// usage: lbm3d_v2 <case.txt>     build: gcc -O3 -march=native -ffp-contract=fast -fopenmp lbm3d_v2.c -o lbm3d_v2 -lm   (needs AVX-512)
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <omp.h>
#include <immintrin.h>
typedef float V __attribute__((vector_size(64),may_alias));typedef float VU __attribute__((vector_size(64),aligned(4),may_alias));
#define Q 27
#define UN _Pragma("GCC unroll 9")
static int cx[Q],cy[Q],cz[Q];static float w[Q];
#define OP(k) (26-(k))
#define MZ(k) ((k)%9+9*(2-(k)/9))
typedef struct{int sv;long a1,a2,wc;int k,s1[3],s2[3];}Expl;      // wc: parent ground cell whose wall-model correction applies to sub-step 2 (-1 = none); explosion entry: source populations in the parent for sub-steps 1 and 2 and signed slopes
typedef struct{int sv;long i;}Lnk;
typedef struct{int NX,NY,NZ,ox,oy,oz,gd;long N,NC;float*f,*g,tau,z0,nu;unsigned char*s;int*blk;long nsb;int*src;unsigned char*wm,*wmany;float*sv,*phi;long nsv,nexp;
 Expl*ex;Lnk*la,*lb,*lc;long na,nb,nc;long*cov,ncov;float*t0x,*t0z;}Lev;
static Lev L[8];static int nl;static float Cs;
static inline V sq(V a){return (V)_mm512_sqrt_ps((__m512)a);}
static inline void back(V k0,V k1,V k2,V u,V*fm,V*f0,V*fp){V m1=k1+u*k0,m2=k2+u*(k1+m1);V h=(V){}+.5f;*f0=k0-m2;*fp=h*(m2+m1);*fm=h*(m2-m1);}
static inline void collide(V*F,V t0,V csq){
 V A0[9],A1[9],A2[9];UN for(int j=0;j<9;j++){V p=F[3*j],q=F[3*j+1],r=F[3*j+2];A2[j]=r+p;A1[j]=r-p;A0[j]=A2[j]+q;}
 V M00[3],M10[3],M20[3],M01[3],M11[3],M02[3];UN for(int c=0;c<3;c++){int o=3*c;M02[c]=A0[o+2]+A0[o];M00[c]=M02[c]+A0[o+1];M10[c]=A1[o]+A1[o+1]+A1[o+2];M20[c]=A2[o]+A2[o+1]+A2[o+2];M01[c]=A0[o+2]-A0[o];M11[c]=A1[o+2]-A1[o];}
 V one=(V){}+1.f,t=(V){}+1.f/3;V m002=M00[2]+M00[0],r1=m002+M00[1],rho=one+r1,ir=one/rho;
 V u=(M10[0]+M10[1]+M10[2])*ir,v=(M01[0]+M01[1]+M01[2])*ir,x=(M00[2]-M00[0])*ir;
 V dxx=(M20[0]+M20[1]+M20[2]-t*r1)*ir-u*u,dyy=(M02[0]+M02[1]+M02[2]-t*r1)*ir-v*v,dzz=(m002-t*r1)*ir-x*x;   // (m200+1/3)/rho-1/3 = (m200-r1/3)/rho
 V dxy=(M11[0]+M11[1]+M11[2])*ir-u*v,dxz=(M10[2]-M10[0])*ir-u*x,dyz=(M01[2]-M01[0])*ir-v*x;
 V tr=(dxx+dyy+dzz)*t;dxx-=tr;dyy-=tr;dzz-=tr;V o=dxy*dxy+dxz*dxz+dyz*dyz,q=sq(dxx*dxx+dyy*dyy+dzz*dzz+o+o);
 V om=(one+one)/(t0+sq(t0*t0+csq*q)),b=one-om;
 V Cx=t+b*dxx,Cy=t+b*dyy,Cz=t+b*dzz,a=b*dxy,c=b*dxz,d=b*dyz,z=(V){},two=one+one;
 V k220=Cx*Cy+two*a*a,k202=Cx*Cz+two*c*c,k022=Cy*Cz+two*d*d,k211=Cx*d+two*a*c,k121=Cy*c+two*a*d,k112=Cz*a+two*c*d,k222=Cx*Cy*Cz+two*(Cx*d*d+Cy*c*c+Cz*a*a)+(two+two)*two*a*c*d;
 V K[3][9];   // K[c][a+3b]
 back(one,z,Cz,x,&K[0][0],&K[1][0],&K[2][0]);back(z,c,z,x,&K[0][1],&K[1][1],&K[2][1]);back(Cx,z,k202,x,&K[0][2],&K[1][2],&K[2][2]);
 back(z,d,z,x,&K[0][3],&K[1][3],&K[2][3]);back(a,z,k112,x,&K[0][4],&K[1][4],&K[2][4]);back(z,k211,z,x,&K[0][5],&K[1][5],&K[2][5]);
 back(Cy,z,k022,x,&K[0][6],&K[1][6],&K[2][6]);back(z,k121,z,x,&K[0][7],&K[1][7],&K[2][7]);back(k220,z,k222,x,&K[0][8],&K[1][8],&K[2][8]);
 UN for(int e=0;e<3;e++){V J[3][3];UN for(int i=0;i<3;i++)back(K[e][i],K[e][i+3],K[e][i+6],v,&J[0][i],&J[1][i],&J[2][i]);
  UN for(int j=0;j<3;j++){V p,q2,r;back(J[j][0],J[j][1],J[j][2],u,&p,&q2,&r);int n=9*e+3*j;F[n]=rho*p-w[n];F[n+1]=rho*q2-w[n+1];F[n+2]=rho*r-w[n+2];}}}
static void feq(float r,float a,float b,float c,float*o){float X[3]={(1.f/3-a+a*a)/2,2.f/3-a*a,(1.f/3+a+a*a)/2},Y[3]={(1.f/3-b+b*b)/2,2.f/3-b*b,(1.f/3+b+b*b)/2},Z[3]={(1.f/3-c+c*c)/2,2.f/3-c*c,(1.f/3+c+c*c)/2};
 for(int k=0;k<Q;k++)o[k]=r*X[k%3]*Y[k/3%3]*Z[k/9]-w[k];}
static inline void macro(const Lev*l,const float*f,long i,float*o){float r=0,a=0,b=0,c=0;for(int k=0;k<Q;k++){float h=f[k*l->N+i];r+=h;a+=h*cx[k];b+=h*cy[k];c+=h*cz[k];}float q=1/(1+r);o[0]=r;o[1]=a*q;o[2]=b*q;o[3]=c*q;}
static inline int in(const Lev*l,int x,int y,int z){return x>=0&&y>=0&&z>=0&&x<l->NX&&y<l->NY&&z<l->NZ;}
#define ID(l,x,y,z) (((long)(z)*(l)->NY+(y))*(l)->NX+(x))
static void push(Lnk**a,long*n,long*cap,int sv,long i){if(*n==*cap){*cap=*cap?*cap*2:1<<16;*a=realloc(*a,*cap*sizeof(Lnk));}(*a)[(*n)++]=(Lnk){sv,i};}
static void build(int n){Lev*l=L+n,*p=n?L+n-1:0,*c=n+1<nl?L+n+1:0;long N=l->N;int NX=l->NX,NY=l->NY,NZ=l->NZ;
 l->blk=malloc(l->NC/16*4);l->nsb=0;
 for(long b=0;b<l->NC/16;b++){int z=b*16/((long)NX*NY),y=b*16/NX%NY,x0=b*16%NX,any=0,spec=0;for(int q=0;q<16;q++){int x=x0+q;if(l->s[b*16+q]==0)any=1;
    for(int k=0;k<Q&&!spec;k++){int sx=x-cx[k],sy=y-cy[k],sz=z-cz[k];if(!in(l,sx,sy,sz)||l->s[ID(l,sx,sy,sz)])spec=1;}}
  if(n==0&&(x0==0||x0+16==NX))spec=1;l->blk[b]=!any?-2:spec?(int)l->nsb++:-1;}
 l->src=malloc(l->nsb*Q*16*4);l->wm=calloc(l->nsb*16,1);l->wmany=calloc(l->nsb,1);l->nsv=1;long cexp=0,ca=0,cb=0,cc=0;l->ex=0;l->nexp=0;l->la=l->lb=l->lc=0;l->na=l->nb=l->nc=0;
 #define FI(k,x,y,z) ((long)(k)*N+ID(l,x,y,z))
 for(long b=0;b<l->NC/16;b++){int m=l->blk[b];if(m<0)continue;int z=b*16/((long)NX*NY),y=b*16/NX%NY,x0=b*16%NX;
  for(int q=0;q<16;q++){int x=x0+q;long i=b*16+q;int*S=l->src+(long)m*Q*16;
   if(l->s[i]||(n==0&&(x==0||x==NX-1))){for(int k=0;k<Q;k++)S[k*16+q]=-1;continue;}
   int nb=0,face=0,nf=0;
   for(int k=0;k<Q;k++){int sx=x-cx[k],sy=y-cy[k],sz=z-cz[k];long own=FI(OP(k),x,y,z),r=-1;int wall=0;
    if(sz<0&&l->gd){r=own;wall=1;}
    else if(n==0){sy=(sy+NY)%NY;int kk=k;if(sz>=NZ){sz=NZ-1;kk=MZ(k);}if(l->s[ID(l,sx,sy,sz)]==1){r=own;wall=1;}else r=FI(kk,sx,sy,sz);}
    else if(!in(l,sx,sy,sz)){   // from the parent
     #define DIV2(a) ((a)>=0?(a)/2:-((1-(a))/2))
     int X[3]={l->ox+DIV2(sx),l->oy+DIV2(sy),l->oz+DIV2(sz)};long j=ID(p,X[0],X[1],X[2]);
     if(p->s[j]==1)r=own;
     else{if(l->nexp==cexp){cexp=cexp?cexp*2:1<<16;l->ex=realloc(l->ex,cexp*sizeof(Expl));}Expl*e=l->ex+l->nexp++;memset(e,0,sizeof*e);e->sv=l->nsv++;r=-1-e->sv;e->a1=(long)k*p->N+j;e->k=k;e->wc=-1;
      int st[3]={1,p->NX,p->NX*p->NY},d1[3]={sx,sy,sz};
      for(int a=0;a<3;a++){int sg=(d1[a]&1)?1:-1,Y[3]={X[0],X[1],X[2]},Z[3]={X[0],X[1],X[2]};Y[a]++;Z[a]--;if(in(p,Y[0],Y[1],Y[2])&&in(p,Z[0],Z[1],Z[2])&&p->s[ID(p,Y[0],Y[1],Y[2])]!=1&&p->s[ID(p,Z[0],Z[1],Z[2])]!=1)e->s1[a]=sg*st[a];}
      int t2[3]={x-2*cx[k],y-2*cy[k],z-2*cz[k]};int W[3]={l->ox+DIV2(t2[0]),l->oy+DIV2(t2[1]),l->oz+DIV2(t2[2])};
      if((t2[2]<0&&l->gd)||p->s[ID(p,W[0],W[1],W[2])]==1){e->a2=(long)OP(k)*p->N+j;if(t2[2]<0&&X[2]==0&&l->gd)e->wc=j;}
      else{e->a2=(long)k*p->N+ID(p,W[0],W[1],W[2]);for(int a=0;a<3;a++){int sg=(t2[a]&1)?1:-1,Y[3]={W[0],W[1],W[2]},Z[3]={W[0],W[1],W[2]};Y[a]++;Z[a]--;if(in(p,Y[0],Y[1],Y[2])&&in(p,Z[0],Z[1],Z[2])&&p->s[ID(p,Y[0],Y[1],Y[2])]!=1&&p->s[ID(p,Z[0],Z[1],Z[2])]!=1)e->s2[a]=sg*st[a];}}}}
    else if(l->s[ID(l,sx,sy,sz)]==1){r=own;wall=1;}
    else r=FI(k,sx,sy,sz);
    if(wall){nb++;int a=abs(cx[k])+abs(cy[k])+abs(cz[k]);if(a==1){nf++;face=cx[k]==1?1:cx[k]==-1?2:cy[k]==1?3:cy[k]==-1?4:cz[k]==1?5:6;}}
    S[k*16+q]=(int)r;}
   if(nf==1&&nb==9){   // a flat wall: the nine links must all belong to this one face (6 of them + 3 of an opposite corner in a diagonal gap also make 9)
    int n1=(face-1)/2,sg=(face&1)?1:-1,flat=1;for(int k=0;k<Q;k++){int cc[3]={cx[k],cy[k],cz[k]};if(cc[n1]!=sg)continue;int sx=x-cx[k],sy=y-cy[k],sz=z-cz[k];if(sz<0&&l->gd)continue;if(n==0)sy=(sy+NY)%NY;if(!in(l,sx,sy,sz)||l->s[ID(l,sx,sy,sz)]!=1)flat=0;}
    if(flat){l->wm[(long)m*16+q]=face;l->wmany[m]=1;}}
  }}
 // links whose path crosses the child grid: average of the 8 sub-cells
 char*grd=0;long cg=0;
 #define GR(b_) {if(l->nc>cg){cg=l->nc*2+1024;grd=realloc(grd,cg);}grd[l->nc-1]=(b_);}
 if(c){
  for(int z=c->oz?c->oz-1:0;z<=(c->oz+c->NZ/2)&&z<NZ;z++)for(int y=c->oy-1;y<=c->oy+c->NY/2;y++)for(int x=c->ox-1;x<=c->ox+c->NX/2;x++){long i=ID(l,x,y,z);if(l->s[i])continue;
   for(int k=0;k<Q;k++){int hit=0;int Y1[8][3],Y2[8][3];for(int e=0;e<8;e++){int yy[3]={2*(x-c->ox)+(e&1),2*(y-c->oy)+(e>>1&1),2*(z-c->oz)+(e>>2&1)};int C[3]={cx[k],cy[k],cz[k]};for(int a=0;a<3;a++){Y1[e][a]=yy[a]-C[a];Y2[e][a]=yy[a]-2*C[a];}if(in(c,Y1[e][0],Y1[e][1],Y1[e][2])||in(c,Y2[e][0],Y2[e][1],Y2[e][2]))hit=1;}
    if(!hit)continue;int m=l->blk[i/16];if(m<0){fprintf(stderr,"block\n");exit(9);}int*S=l->src+(long)m*Q*16+k*16+i%16;int sv=(int)l->nsv++;long own=(long)OP(k)*N+i,old=*S;
    for(int e=0;e<8;e++){int*a=Y1[e],*b=Y2[e];if(in(c,a[0],a[1],a[2])){long j=ID(c,a[0],a[1],a[2]);if(c->s[j]==1){push(&l->lc,&l->nc,&cc,sv,own);GR(0)}else push(&l->lb,&l->nb,&cb,sv,(long)k*c->N+j);}
     else if(a[2]<0&&c->gd){push(&l->lc,&l->nc,&cc,sv,own);GR(1)}
     else if(in(c,b[0],b[1],b[2])){long j=ID(c,b[0],b[1],b[2]);if(c->s[j]==1){push(&l->lc,&l->nc,&cc,sv,own);GR(0)}else push(&l->la,&l->na,&ca,sv,(long)k*c->N+j);}
     else{push(&l->lc,&l->nc,&cc,sv,old>=0?old:own);GR(old==own&&z==0&&cz[k]==1&&c->gd)}}
    *S=-1-sv;}}
  
  // covered parent cells next to the interface keep the average of their 8 children (needed by the linear explosion)
  long cap=0;l->cov=0;l->ncov=0;for(int z=0;z<c->NZ/2;z++)for(int y=0;y<c->NY/2;y++)for(int x=0;x<c->NX/2;x++){if(x>1&&y>1&&x<c->NX/2-2&&y<c->NY/2-2&&z<c->NZ/2-2&&(z>1||c->gd))continue;long i=ID(l,x+c->ox,y+c->oy,z+c->oz);if(l->s[i]!=2)continue;if(l->ncov==cap){cap=cap?cap*2:4096;l->cov=realloc(l->cov,cap*16);}l->cov[2*l->ncov]=i;l->cov[2*l->ncov+1]=ID(c,2*x,2*y,2*z);l->ncov++;}
 }
 l->sv=calloc(l->nsv+16,4);l->phi=calloc(l->nsv+16,4);if(c)for(long e=0;e<l->nc;e++){long k=l->lc[e].i/N,i=l->lc[e].i%N;if(cz[k]==-1&&i<(long)NX*NY&&cz[OP(k)]==1&&grd[e])l->phi[l->lc[e].sv]+=.125f;}free(grd);
 fprintf(stderr,"level %d: %dx%dx%d = %.2fM cells, special blocks %.1f%%, explosion %ld, coalescence %ld, tau %.6f\n",n,NX,NY,NZ,l->NC/1e6,100.*l->nsb/(l->NC/16),l->nexp,l->na+l->nb+l->nc,l->tau);}
static inline int walld(const Lev*l,long i,int c,float*D){   // D: tangential momentum that must be added to the nine bounce-back links of this cell to give the wall-model stress
 float a[4];macro(l,l->f,i,a);int n=(c-1)/2,sg=(c&1)?1:-1;float u[3]={a[1],a[2],a[3]};u[n]=0;float U=sqrtf(u[0]*u[0]+u[1]*u[1]+u[2]*u[2]);if(U<1e-9f)return 0;
 float rho=1+a[0],us;if(c==5&&l->z0>0)us=.4f*U/logf((.5f+l->z0)/l->z0);
 else{us=sqrtf(l->nu*U/.5f);if(.5f*us/l->nu>11.81f)us=powf(U/8.3f*powf(l->nu/.5f,1.f/7),7.f/8);}
 for(int t=0;t<3;t++)D[t]=-rho*us*us*u[t]/U;
 for(int k=0;k<Q;k++){int cc[3]={cx[k],cy[k],cz[k]};if(cc[n]!=sg)continue;float h=l->f[OP(k)*l->N+i]+w[k];for(int t=0;t<3;t++)if(t!=n)D[t]-=2*h*cc[t];}
 return 1;}
static inline void wallfn(Lev*l,float*G,int m,long i0){const int*S=l->src+(long)m*Q*16;
 for(int q=0;q<16;q++){int c=l->wm[(long)m*16+q];float D[3];if(!c||!walld(l,i0+q,c,D))continue;int n=(c-1)/2,sg=(c&1)?1:-1;
  for(int k=0;k<Q;k++){int cc[3]={cx[k],cy[k],cz[k]};if(cc[n]!=sg)continue;float s=0;for(int t=0;t<3;t++)if(t!=n)s+=cc[t]*D[t];int e=S[k*16+q];G[k*16+q]+=18*w[k]*s*(e>=0?1.f:l->phi[-1-e]);}}}
static void sweep(Lev*l){long N=l->N;int NX=l->NX,NY=l->NY;long off[Q];for(int k=0;k<Q;k++)off[k]=-((long)cx[k]+(long)cy[k]*NX+(long)cz[k]*NX*NY);V csq=(V){}+18*1.41421356f*Cs*Cs;
 #pragma omp parallel for schedule(dynamic,256)
 for(long b=0;b<l->NC/16;b++){int m=l->blk[b];if(m==-2)continue;long i=b*16;V G[Q];V t0=*(const VU*)(l->t0x+i%NX)+l->t0z[i/((long)NX*NY)];
  if(m==-1){UN for(int k=0;k<Q;k++)G[k]=*(const VU*)(l->f+k*N+i+off[k]);}
  else{const int*S=l->src+(long)m*Q*16;for(int k=0;k<Q;k++){__m512i x=_mm512_loadu_si512(S+k*16);__mmask16 e=_mm512_movepi32_mask(x);__m512 r=_mm512_mask_i32gather_ps(_mm512_setzero_ps(),(__mmask16)~e,x,l->f,4);
    if(e)r=_mm512_mask_i32gather_ps(r,e,_mm512_xor_si512(x,_mm512_set1_epi32(-1)),l->sv,4);G[k]=(V)r;}
   if(l->wmany[m])wallfn(l,(float*)G,m,i);}
  collide(G,t0,csq);UN for(int k=0;k<Q;k++)_mm512_stream_ps(l->g+k*N+i,(__m512)G[k]);}
 _mm_sfence();float*t=l->f;l->f=l->g;l->g=t;}
static void explode(Lev*l,int sub){Lev*p=l-1;const float*C=p->f;
 #pragma omp parallel for schedule(static)
 for(long e=0;e<l->nexp;e++){Expl*x=l->ex+e;long a=sub==1?x->a1:x->a2;int*s=sub==1?x->s1:x->s2;float v=C[a];for(int q=0;q<3;q++)if(s[q])v+=.125f*(C[a+s[q]]-C[a-s[q]]);if(sub==2&&x->wc>=0){float D[3];if(walld(p,x->wc,5,D))v+=18*w[x->k]*(cx[x->k]*D[0]+cy[x->k]*D[1]);}l->sv[x->sv]=v;}}
static void addl(Lev*l,const Lnk*a,long n,const float*f){for(long e=0;e<n;e++)l->sv[a[e].sv]+=.125f*f[a[e].i];}
static void advance(int n){Lev*l=L+n;if(n+1<nl){Lev*c=l+1;
  #pragma omp parallel for schedule(static)
  for(long e=0;e<l->ncov;e++){long i=l->cov[2*e],j=l->cov[2*e+1],d[8]={0,1,c->NX,c->NX+1,(long)c->NX*c->NY,(long)c->NX*c->NY+1,(long)c->NX*c->NY+c->NX,(long)c->NX*c->NY+c->NX+1};for(int k=0;k<Q;k++){float s=0;int m=0;for(int q=0;q<8;q++)if(c->s[j+d[q]]!=1){s+=c->f[k*c->N+j+d[q]];m++;}l->f[k*l->N+i]=m?s/m:0;}}
  for(long e=l->nexp+1;e<l->nsv;e++)l->sv[e]=0;
  addl(l,l->la,l->na,c->f);explode(c,1);advance(n+1);addl(l,l->lb,l->nb,c->f);explode(c,2);advance(n+1);addl(l,l->lc,l->nc,l->f);}
 sweep(l);}
typedef struct{int lev;long i[8];float w[8];}Pt;
int main(int argc,char**argv){
 for(int k=0;k<Q;k++){cx[k]=k%3-1;cy[k]=k/3%3-1;cz[k]=k/9-1;float a[3]={1.f/6,2.f/3,1.f/6};w[k]=a[k%3]*a[k/3%3]*a[k/9];}
 FILE*fc=fopen(argv[1],"r");if(!fc)return 2;long steps,sav0;int every,chunk,nt;float nu0,uadv,ust,cw;char out[512],inf[512],tbf[512],ptf[512],ck[512];
 if(fscanf(fc,"%d %ld %ld %d %d %f %f %511s %511s %511s %511s %511s %d %f %f %f",&nl,&steps,&sav0,&every,&chunk,&nu0,&Cs,inf,tbf,ptf,out,ck,&nt,&uadv,&ust,&cw)!=16)return 2;
 double mem=0;for(int n=0;n<nl;n++){Lev*l=L+n;char mf[512];if(fscanf(fc,"%d %d %d %d %d %d %f %511s",&l->NX,&l->NY,&l->NZ,&l->ox,&l->oy,&l->oz,&l->z0,mf)!=8)return 2;if(l->NX%16){fprintf(stderr,"NX must be a multiple of 16\n");return 2;}
  l->gd=n==0||(L[n-1].gd&&l->oz==0);l->NC=(long)l->NX*l->NY*l->NZ;l->N=l->NC+16*37;l->s=calloc(l->N,1);FILE*fm=fopen(mf,"rb");if(!fm||fread(l->s,1,l->NC,fm)!=(size_t)l->NC){fprintf(stderr,"mask %s\n",mf);return 3;}fclose(fm);
  l->nu=nu0*(1<<n);l->tau=.5f+3*l->nu;l->f=aligned_alloc(64,l->N*Q*4);l->g=aligned_alloc(64,l->N*Q*4);l->t0x=malloc(l->NX*4);for(int x=0;x<l->NX;x++){l->t0x[x]=l->tau;if(n==0){float d=(l->NX-1-x)/(.08f*l->NX);if(d<1)l->t0x[x]+=.3f*(1-d)*(1-d);}}l->t0z=calloc(l->NZ,4);if(l->gd)for(int z=0;z<l->NZ;z++)l->t0z[z]=3*.4f*ust*(z+.5f)*expf(-powf((z+.5f)/cw,2));mem+=l->N*Q*8.;}
 fclose(fc);
 for(int n=0;n+1<nl;n++){Lev*l=L+n,*c=l+1;for(int z=0;z<c->NZ/2;z++)for(int y=0;y<c->NY/2;y++)for(int x=0;x<c->NX/2;x++)l->s[ID(l,x+c->ox,y+c->oy,z+c->oz)]=2;}
 int NY=L[0].NY,NZ=L[0].NZ,NX=L[0].NX;float*prof=malloc(NZ*20);{FILE*fp=fopen(inf,"rb");if(!fp||fread(prof,20,NZ,fp)!=(size_t)NZ)return 3;fclose(fp);}   // per height: U, a, sigma_v, sigma_w, b (lattice units); u' = a*r1 + b*r3, w' = sigma_w*r3 gives the shear stress
 float*tb=0;if(nt>0){size_t m=(size_t)nt*NY*NZ*3;tb=malloc(m*4);FILE*fp=fopen(tbf,"rb");if(!fp||fread(tb,4,m,fp)!=m)return 3;fclose(fp);}
 int np=0;Pt*pt=0;{FILE*fp=fopen(ptf,"rb");if(fp){if(fread(&np,4,1,fp)!=1)return 3;pt=calloc(np+1,sizeof(Pt));for(int q=0;q<np;q++){int lv;if(fread(&lv,4,1,fp)!=1||fread(pt[q].i,8,8,fp)!=8||fread(pt[q].w,4,8,fp)!=8)return 3;pt[q].lev=lv;}fclose(fp);}}
 for(int n=0;n<nl;n++)build(n);
 float*A[8];long nav=0,t1=0;for(int n=0;n<nl;n++){Lev*l=L+n;A[n]=calloc(l->N*6,4);
  #pragma omp parallel for schedule(static)
  for(long i=0;i<l->N;i++){float e[Q]={0};if(i<l->NC&&l->s[i]!=1){long z=i/((long)l->NX*l->NY);float h=(z+.5f)/(1<<n);for(int m=n,o=0;m>0;m--){o+=L[m].oz<<(n-m);if(m==1)h+=(float)o/(1<<(n-1));}int k0=h-.5f<0?0:(int)(h-.5f);if(k0>NZ-2)k0=NZ-2;float a=h-.5f-k0;if(a<0)a=0;if(a>1)a=1;feq(1,prof[5*k0]*(1-a)+prof[5*k0+5]*a,0,0,e);}for(int k=0;k<Q;k++)l->f[k*l->N+i]=l->g[k*l->N+i]=e[k];}}
 double*pa=calloc(np*8+1,8);int inch=0;
 {FILE*fk=fopen(ck,"rb");long h[3];if(fk){int ok=fread(h,8,3,fk)==3&&h[0]==L[0].NC+L[nl-1].NC;for(int n=0;ok&&n<nl;n++)ok=fread(L[n].f,4,L[n].N*Q,fk)==(size_t)L[n].N*Q&&fread(A[n],4,L[n].N*6,fk)==(size_t)L[n].N*6;if(!ok){fprintf(stderr,"checkpoint does not match\n");return 4;}t1=h[1];nav=h[2];fclose(fk);fprintf(stderr,"resume at %ld\n",t1);}}
 char pn[600];snprintf(pn,600,"%s.pts",out);FILE*fs=fopen(pn,t1?"r+b":"wb");if(t1){fseek(fs,(t1/((long)every*chunk))*np*8*4,SEEK_SET);}
 double c0=0;for(int n=0;n<nl;n++)c0+=(double)L[n].NC*(1<<n);fprintf(stderr,"memory %.2f GB, %.2fM cell updates per coarse step\n",mem/1e9,c0/1e6);
 double T0=omp_get_wtime(),tc=T0;
 for(long t=t1;t<steps;t++){advance(0);Lev*l=L;float pos=fmodf((float)fmod((double)(t+1)*uadv,(double)(nt?nt:1)),nt?nt:1);int p0=(int)pos;float fr=pos-p0;int p1=nt?(p0+1)%nt:0;if(nt)p0%=nt;
  float ramp=t<200?(t+1)/200.f:1;
  #pragma omp parallel for schedule(static)
  for(int z=0;z<NZ;z++)for(int y=0;y<NY;y++){float a[4],e[Q];long i=ID(l,0,y,z);if(l->s[i]!=1){macro(l,l->f,i+1,a);float u[3]={prof[5*z],0,0};if(nt){const float*b0=tb+(((size_t)p0*NY+y)*NZ+z)*3,*b1=tb+(((size_t)p1*NY+y)*NZ+z)*3;for(int q=0;q<3;q++)u[q]+=ramp*prof[5*z+1+q]*(b0[q]*(1-fr)+b1[q]*fr);u[0]+=ramp*prof[5*z+4]*(b0[2]*(1-fr)+b1[2]*fr);}
     feq(1+a[0],u[0],u[1],u[2],e);for(int k=0;k<Q;k++)l->f[k*l->N+i]=e[k];}
   i=ID(l,NX-1,y,z);if(l->s[i]!=1){macro(l,l->f,i-1,a);feq(1,a[1]>0?a[1]:0,a[2],a[3],e);for(int k=0;k<Q;k++)l->f[k*l->N+i]=e[k];}}
  if((t+1)%every==0){
   for(int q=0;q<np;q++){Pt*p=pt+q;float v[4]={0};for(int m=0;m<8;m++)if(p->w[m]!=0){float a[4];macro(L+p->lev,L[p->lev].f,p->i[m],a);for(int c=0;c<4;c++)v[c]+=p->w[m]*a[c];}
    double*o=pa+q*8;o[0]+=v[1];o[1]+=v[2];o[2]+=v[3];o[3]+=v[0]/3;o[4]+=sqrtf(v[1]*v[1]+v[2]*v[2]+v[3]*v[3]);o[5]+=v[1]*v[1];o[6]+=v[2]*v[2];o[7]+=v[3]*v[3];}
   if(++inch==chunk){for(int q=0;q<np*8;q++){float x=pa[q]/chunk;fwrite(&x,4,1,fs);pa[q]=0;}inch=0;if(np&&!(L[0].f[ID(l,NX/2,NY/2,NZ/2)+13*L[0].N]<1)){fprintf(stderr,"unstable at %ld\n",t);return 1;}}
   if(t>=sav0){nav++;for(int n=0;n<nl;n++){Lev*m=L+n;long N=m->N;
     #pragma omp parallel for schedule(static)
     for(long b=0;b<m->NC/16;b++){if(m->blk[b]==-2)continue;long i=b*16;V r=(V){},x=r,y=r,z=r;UN for(int k=0;k<Q;k++){V h=*(V*)(m->f+k*N+i);r+=h;if(cx[k]==1)x+=h;else if(cx[k]==-1)x-=h;if(cy[k]==1)y+=h;else if(cy[k]==-1)y-=h;if(cz[k]==1)z+=h;else if(cz[k]==-1)z-=h;}
      V q=((V){}+1.f)/(r+1.f);x*=q;y*=q;z*=q;V e=x*x+y*y+z*z;*(VU*)(A[n]+i)+=x;*(VU*)(A[n]+N+i)+=y;*(VU*)(A[n]+2*N+i)+=z;*(VU*)(A[n]+3*N+i)+=r*(1.f/3);*(VU*)(A[n]+4*N+i)+=sq(e);*(VU*)(A[n]+5*N+i)+=e;}}}}
  int last=t==steps-1;
  if((t+1)%((long)every*chunk)==0||last){double now=omp_get_wtime();if(last||now-tc>600){char p[600];snprintf(p,600,"%s.part",ck);FILE*fk=fopen(p,"wb");long h[3]={L[0].NC+L[nl-1].NC,t+1,nav};int ok=fk&&fwrite(h,8,3,fk)==3;for(int n=0;ok&&n<nl;n++)ok=fwrite(L[n].f,4,L[n].N*Q,fk)==(size_t)L[n].N*Q&&fwrite(A[n],4,L[n].N*6,fk)==(size_t)L[n].N*6;if(fk)ok=fclose(fk)==0&&ok;if(ok)rename(p,ck);else remove(p);fflush(fs);tc=now;fprintf(stderr,"t=%ld  %.0fs  %.1f MLUPS\n",t+1,now-T0,c0*(t+1-t1)/(now-T0)/1e6);}}}
 fclose(fs);
 for(int n=0;n<nl;n++){char p[600];snprintf(p,600,"%s.L%d",out,n);FILE*fo=fopen(p,"wb");Lev*l=L+n;for(int c=0;c<6;c++){for(long i=0;i<l->NC;i++)A[n][c*l->N+i]/=nav?nav:1;fwrite(A[n]+c*l->N,4,l->NC,fo);}fclose(fo);}
 fprintf(stderr,"done %ld steps %.0fs %.1f MLUPS averaged %ld samples\n",steps-t1,omp_get_wtime()-T0,c0*(steps-t1)/(omp_get_wtime()-T0)/1e6,nav);return 0;}
