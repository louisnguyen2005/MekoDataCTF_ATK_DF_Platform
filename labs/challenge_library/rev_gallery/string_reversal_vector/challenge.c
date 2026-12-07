#include <stdio.h>
#include <string.h>
static void flag(void){FILE*f=fopen("/flag.txt","r");char b[256]={0};if(f){fgets(b,sizeof(b),f);fclose(f);puts(b);}else puts("flag unavailable");}
int main(void){char s[128];setvbuf(stdout,0,_IONBF,0);puts("Vector relay token:");if(!fgets(s,sizeof(s),stdin))return 0;s[strcspn(s,"\r\n")]=0;char r[128];size_t n=strlen(s);for(size_t i=0;i<n;i++)r[i]=s[n-i-1];r[n]=0;if(!strcmp(r,"7-ROTCEV"))flag();else puts("relay rejected");return 0;}
