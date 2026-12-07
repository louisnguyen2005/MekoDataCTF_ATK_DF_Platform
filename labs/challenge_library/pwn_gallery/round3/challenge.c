#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#ifndef VARIANT
#define VARIANT 1
#endif
static void flag(void){FILE*f=fopen("/flag.txt","r");char s[256]={0};if(f){fgets(s,sizeof(s),f);fclose(f);puts(s);}else puts("flag unavailable");}
int main(void){setvbuf(stdout,NULL,_IONBF,0);
#if VARIANT == 1
  unsigned balance=10;int debit=0;puts("Debit amount:");if(scanf("%d",&debit)!=1)return 0;balance-=debit;if(balance>100)flag();else puts("balance normal");
#elif VARIANT == 2
  struct Note{char text[24];uint32_t admin;};struct Note*p=calloc(1,sizeof(*p));if(!p)return 1;puts("Heap note:");read(0,p->text,64);if(p->admin==0x4d454b4f)flag();else puts("saved");free(p);
#elif VARIANT == 3
  struct Packet{char name[16];unsigned char admitted;};struct Packet p={0};puts("Packet name:");read(0,p.name,17);if(p.admitted)flag();else puts("rejected");
#elif VARIANT == 4
  struct Vault{char secret[256];char display[32];};struct Vault v={0};FILE*f=fopen("/flag.txt","r");if(f){fgets(v.secret,sizeof(v.secret),f);fclose(f);}strcpy(v.display,"public log");int offset=0;puts("Display offset:");if(scanf("%d",&offset)!=1)return 0;if(offset>=-256&&offset<0)puts(v.display+offset);else puts(v.display);
#elif VARIANT == 5
  union Badge{char label[16];uint64_t capability;};union Badge b={0};puts("Badge label:");read(0,b.label,8);if(b.capability==0x4d454b4f4d454b4fULL)flag();else puts("badge denied");
#else
#error unsupported VARIANT
#endif
  return 0;}
