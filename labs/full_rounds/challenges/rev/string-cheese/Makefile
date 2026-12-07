CC ?= gcc
CFLAGS := -O2 -fPIE -fstack-protector-strong -D_FORTIFY_SOURCE=2
LDFLAGS := -pie -Wl,-z,relro,-z,now

challenge: string_cheese.c
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $<
	strip --strip-all $@

clean:
	rm -f challenge
.PHONY: clean
