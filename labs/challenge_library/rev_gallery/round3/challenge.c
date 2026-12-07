#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifndef VARIANT
#define VARIANT 1
#endif
static void flag(void){FILE*f=fopen("/flag.txt","r");char b[256]={0};if(f){fgets(b,sizeof(b),f);fclose(f);puts(b);}else puts("flag unavailable");}
static uint8_t rol(uint8_t x,unsigned n){return (uint8_t)((x<<n)|(x>>(8-n)));}
int main(void){char s[128];setvbuf(stdout,NULL,_IONBF,0);puts("Telemetry key:");if(!fgets(s,sizeof(s),stdin))return 0;s[strcspn(s,"\r\n")]=0;int ok=1;
#if VARIANT == 1
  const uint8_t t[]={140,5,98,52,233,156,180,137};if(strlen(s)!=sizeof(t))ok=0;else for(unsigned i=0;i<sizeof(t);i++)ok &= rol((uint8_t)s[i],i%5+1)==t[i];
#elif VARIANT == 2
  uint32_t h=2166136261u;for(size_t i=0;i<strlen(s);i++)h=(h^(uint8_t)s[i])*16777619u;ok=strlen(s)==7 && h==0x6534fcf4u;
#elif VARIANT == 3
  const uint8_t perm[]={2,0,4,1,6,3,5},t[]={66,79,84,82,50,73,45};if(strlen(s)!=7)ok=0;else for(unsigned i=0;i<7;i++)ok &= (uint8_t)s[perm[i]]==t[i];
#elif VARIANT == 4
  const uint8_t bytecode[]={1,106,2,41,3,1,117,2,58,3,1,6,2,75,3,1,25,2,92,3,1,57,2,109,3,1,83,2,126,3,1,188,2,143,3};uint8_t expected[8]={0},acc=0;unsigned j=0;for(unsigned pc=0;pc<sizeof(bytecode);){uint8_t op=bytecode[pc++];if(op==1)acc=bytecode[pc++];else if(op==2)acc^=bytecode[pc++];else if(op==3)expected[j++]=acc;}if(strlen(s)!=7)ok=0;else for(unsigned i=0;i<7;i++)ok &= (uint8_t)s[i]==expected[i];
#elif VARIANT == 5
  const uint8_t t[]={20,18,18,4,2,10,101,19};if(strlen(s)!=sizeof(t))ok=0;else for(unsigned i=0;i<sizeof(t);i++)ok &= (uint8_t)(((uint8_t)s[i]+3*i)^0x5a)==t[i];
#else
#error unsupported VARIANT
#endif
  if(ok)flag();else puts("telemetry rejected");return 0;}
