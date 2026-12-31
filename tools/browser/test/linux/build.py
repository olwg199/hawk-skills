import pathlib,tarfile,zlib,struct,stat,itertools,hashlib,json
P=pathlib.Path
raw=P("linux-kernel").read_bytes()
start,size=struct.unpack_from("<II",raw,8)
kernel=zlib.decompress(raw[start:start+size],31)
assert kernel[56:60]==b"ARMd"
P("kernel").write_bytes(kernel)
index=itertools.count(1)
out=open('initrd','wb')
def entry(name,mode,data=b'',major=0,minor=0):
    name=name.encode()+b'\x00'
    fields=[next(index),mode,0,0,1,0,len(data),0,0,major,minor,len(name),0]
    out.write(b'070701'+b''.join(('%08x'%v).encode() for v in fields)+name)
    out.write(b'\x00'*(-out.tell()%4))
    out.write(data)
    out.write(b'\x00'*(-out.tell()%4))
with tarfile.open("guest.tar") as archive:
    for f in archive:
        n=f.name.removeprefix("./")
        if n in ('','.', 'etc/resolv.conf','etc/hosts','init') or n.startswith(('boot/','usr/share/doc/','usr/share/man/','usr/share/locale/','var/cache/')):continue
        if f.isdir():entry(n,stat.S_IFDIR|f.mode)
        elif f.issym():entry(n,stat.S_IFLNK|0o777,f.linkname.encode())
        elif f.ischr():entry(n,stat.S_IFCHR|f.mode,b'',f.devmajor,f.devminor)
        elif f.isfile() or f.islnk():entry(n,stat.S_IFREG|f.mode,archive.extractfile(f).read())
entry("etc/hosts",0o100644,b"127.0.0.1 localhost alpha.test beta.test\n::1 localhost\n")
entry("etc/resolv.conf",0o100644,b"nameserver 192.0.2.1\noptions attempts:1 timeout:1\n")
entry("init",0o100755,P("start").read_bytes())
entry("bootlab",0o100755,P("init").read_bytes())
entry("lab",0o40755)
for f in sorted(P('media').rglob('*')):
    name='lab/'+str(f.relative_to('media'))
    if f.is_symlink():raise ValueError(name)
    if f.is_dir():entry(name,0o40755)
    else:entry(name,0o100644,f.read_bytes())
eid=''.join(chr(97+int(c,16)) for c in hashlib.sha256(b'/lab/extension').hexdigest()[:32])
entry('lab/id',0o100644,eid.encode())
entry('lab/native',0o100755,b'#!/bin/sh\nexec /usr/bin/node /lab/src/bridge.js "$@"\n')
entry('lab/local.hawkbrowser.json',0o100644,json.dumps(dict(name='local.hawkbrowser',description='Isolated test',path='/lab/native',type='stdio',allowed_origins=['chrome-extension://'+eid+'/'])).encode())
entry('TRAILER!!!',0)
out.write(b'\0'*(-out.tell()%512))
out.close()
