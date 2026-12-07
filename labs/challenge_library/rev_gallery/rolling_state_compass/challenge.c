#include <stdio.h>
#include <string.h>
#include <stdint.h>
static const uint8_t targets[]={201,189,97,66,173,18,154,192};
static uint8_t rol8(uint8_t x,unsigned r){r&=7;return (uint8_t)((x<<r)|(x>>(8-r)));}
static void flag(void){FILE*f=fopen("/flag.txt","r");char b[256]={0};if(f){fgets(b,sizeof(b),f);fclose(f);puts(b);}else puts("flag unavailable");}
int main(void){char s[128];uint8_t state=0x42;setvbuf(stdout,0,_IONBF,0);puts("Compass state token:");if(!fgets(s,sizeof(s),stdin))return 0;s[strcspn(s,"\r\n")]=0;if(strlen(s)!=sizeof(targets)){puts("wrong length");return 0;}unsigned ok=1;for(unsigned i=0;i<sizeof(targets);i++){state=(uint8_t)(state*13u+7u);uint8_t v=(uint8_t)(rol8((uint8_t)s[i],(i%5)+1)^state);ok &= v==targets[i];}if(ok)flag();else puts("compass locked");return 0;}
