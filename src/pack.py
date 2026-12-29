# model.glb -> model.json：同一份 GLB 字节分段转 base64，公开分享时也能正常读取
import base64,os,re
b=open('build/model.glb','rb').read(); n=196608; L=[base64.b64encode(b[i:i+n]).decode() for i in range(0,len(b),n)]
open('docs/model.json','w',newline='\n').write('[\n'+',\n'.join('"%s"'%x for x in L)+'\n]\n'); z=os.path.getsize('docs/model.json')
s=open('docs/app.js',encoding='utf8').read(); s=re.sub(r'MODEL_BYTES = \d+','MODEL_BYTES = %d'%z,s)
a="fetchBytes('model.glb', MODEL_BYTES)]);"
if a in s:
    s=s.replace(a,"fetchBytes('model.json', MODEL_BYTES)]);").replace("parseAsync(buf, '')","parseAsync(unpack(buf), '')").replace("let anim, bones,","function unpack(buf) {                                         // model.json 是分段 base64 的标准 GLB\n  const parts = JSON.parse(new TextDecoder().decode(buf)).map(t => Uint8Array.from(atob(t), c => c.charCodeAt(0)));\n  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out.buffer;\n}\nlet anim, bones,",1)
assert 'unpack(buf)' in s; open('docs/app.js','w',encoding='utf8',newline='\n').write(s); print(z,len(L))
