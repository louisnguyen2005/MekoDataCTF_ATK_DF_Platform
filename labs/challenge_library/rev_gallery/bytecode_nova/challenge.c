#include <stdio.h>
#include <string.h>
#include <stdint.h>
enum { PUSH=1, XOR=2, STORE=3, HALT=255 };
static const uint8_t code[]={PUSH,0x6c,XOR,0x22,STORE,PUSH,0x6d,XOR,0x22,STORE,PUSH,0x74,XOR,0x22,STORE,PUSH,0x63,XOR,0x22,STORE,PUSH,0x0f,XOR,0x22,STORE,PUSH,0x17,XOR,0x22,STORE,HALT};
static void flag(void){FILE*f=fopen("/flag.txt","r");char b[256]={0};if(f){fgets(b,sizeof(b),f);fclose(f);puts(b);}else puts("flag unavailable");}
int main(void){char s[128];uint8_t stack[16],out[16];unsigned sp=0,n=0;setvbuf(stdout,0,_IONBF,0);puts("Nova VM passphrase:");if(!fgets(s,sizeof(s),stdin))return 0;s[strcspn(s,"\r\n")]=0;for(size_t pc=0;pc<sizeof(code);){uint8_t op=code[pc++];if(op==PUSH)stack[sp++]=code[pc++];else if(op==XOR){if(!sp)return 1;stack[sp-1]^=code[pc++];}else if(op==STORE){if(!sp)return 1;out[n++]=stack[--sp];}else if(op==HALT)break;else return 1;}out[n]=0;if(strlen(s)==n&&!memcmp(s,out,n))flag();else puts("VM halted: mismatch");return 0;}
