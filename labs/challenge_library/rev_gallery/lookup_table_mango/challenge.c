#include <stdio.h>
#include <string.h>
static const unsigned char table[]={117,132,134,148,147,56,62,172};
static void flag(void){FILE*f=fopen("/flag.txt","r");char b[256]={0};if(f){fgets(b,sizeof(b),f);fclose(f);puts(b);}else puts("flag unavailable");}
int main(void){char s[128];setvbuf(stdout,0,_IONBF,0);puts("Mango inventory key:");if(!fgets(s,sizeof(s),stdin))return 0;s[strcspn(s,"\r\n")]=0;if(strlen(s)!=sizeof(table)){puts("invalid length");return 0;}unsigned ok=1;for(unsigned i=0;i<sizeof(table);i++){unsigned char x=(unsigned char)s[i];x=(unsigned char)(((x^((i+1)*9)) + 0x31)&0xff);ok &= x==table[i];}if(ok)flag();else puts("inventory mismatch");return 0;}
