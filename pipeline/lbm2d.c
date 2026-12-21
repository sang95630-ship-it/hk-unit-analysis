// D2Q9 BGK LBM with Smagorinsky; inlet left (equilibrium u0), outlet right (copy), periodic top/bottom, bounce-back solids
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
int main(int argc,char**argv){
 int NX=atoi(argv[1]),NY=atoi(argv[2]),STEPS=atoi(argv[3]),AVG=atoi(argv[4]);double u0=0.05,tau0=0.58;
 FILE*fm=fopen(argv[5],"rb");unsigned char*s=malloc(NX*NY);fread(s,1,NX*NY,fm);fclose(fm);
 const int cx[9]={0,1,0,-1,0,1,-1,-1,1},cy[9]={0,0,1,0,-1,1,1,-1,-1},op[9]={0,3,4,1,2,7,8,5,6};
 const double w[9]={4./9,1./9,1./9,1./9,1./9,1./36,1./36,1./36,1./36};
 size_t N=(size_t)NX*NY;double*f=malloc(N*9*8),*g=malloc(N*9*8),*ax=calloc(N,8),*ay=calloc(N,8);
 for(size_t i=0;i<N;i++)for(int k=0;k<9;k++){double cu=3*(cx[k]*u0);f[i*9+k]=w[k]*(1+cu+.5*cu*cu-1.5*u0*u0);}
 for(int t=0;t<STEPS;t++){
  for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){size_t i=(size_t)y*NX+x;double*F=f+i*9;
   if(s[i]){continue;}
   double r=0,ux=0,uy=0;for(int k=0;k<9;k++){r+=F[k];ux+=F[k]*cx[k];uy+=F[k]*cy[k];}ux/=r;uy/=r;
   if(x==0){ux=u0;uy=0;r=1;}
   double usq=1.5*(ux*ux+uy*uy),feq[9],Pxx=0,Pyy=0,Pxy=0;
   for(int k=0;k<9;k++){double cu=3*(cx[k]*ux+cy[k]*uy);feq[k]=w[k]*r*(1+cu+.5*cu*cu-usq);double fn=F[k]-feq[k];Pxx+=cx[k]*cx[k]*fn;Pyy+=cy[k]*cy[k]*fn;Pxy+=cx[k]*cy[k]*fn;}
   double Q=sqrt(Pxx*Pxx+Pyy*Pyy+2*Pxy*Pxy),Cs=0.16;double tau=0.5*(tau0+sqrt(tau0*tau0+18*Cs*Cs*Q/r));
   if(x==0)for(int k=0;k<9;k++)F[k]=feq[k];
   else for(int k=0;k<9;k++)F[k]+= (feq[k]-F[k])/tau;
   if(t>=STEPS-AVG){ax[i]+=ux;ay[i]+=uy;}
  }
  for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){size_t i=(size_t)y*NX+x;if(s[i])continue;
   for(int k=0;k<9;k++){int xn=x+cx[k],yn=(y+cy[k]+NY)%NY;if(xn<0)xn=0;if(xn>=NX)xn=NX-1;size_t j=(size_t)yn*NX+xn;
    if(s[j])g[i*9+op[k]]=f[i*9+k];else g[j*9+k]=f[i*9+k];}}
  for(int y=0;y<NY;y++){size_t a=(size_t)y*NX+NX-1,b=a-1;if(s[a]||s[b])continue;double r=0,ux=0,uy=0;for(int k=0;k<9;k++){r+=g[b*9+k];ux+=g[b*9+k]*cx[k];uy+=g[b*9+k]*cy[k];}ux/=r;uy/=r;double usq=1.5*(ux*ux+uy*uy);for(int k=0;k<9;k++){double cu=3*(cx[k]*ux+cy[k]*uy);g[a*9+k]=w[k]*(1+cu+.5*cu*cu-usq);}}
  double*tmp=f;f=g;g=tmp;
  if(t%2000==0){double m=0;for(size_t i=0;i<N;i++){if(s[i])continue;double r=0;for(int k=0;k<9;k++)r+=f[i*9+k];if(!(r==r)){fprintf(stderr,"NaN at %d\n",t);return 1;}}fprintf(stderr,"t=%d\n",t);}
 }
 FILE*fo=fopen(argv[6],"wb");for(size_t i=0;i<N;i++){float a=ax[i]/AVG/u0,b=ay[i]/AVG/u0;fwrite(&a,4,1,fo);fwrite(&b,4,1,fo);}fclose(fo);return 0;}
