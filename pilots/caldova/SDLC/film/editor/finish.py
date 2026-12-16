"""Embed English captions and chapters. Export the optimizer sequence with its own soundtrack fades."""
from pathlib import Path
import re,json,subprocess as sp
base=Path(__file__).resolve().parent
original=base.parent/'Caldova-Checkout-master.mp4'
src=base.parent/'Caldova-Checkout-audio.mp4'
if original.exists():
 sp.run(['ffmpeg','-v','error','-y','-i',original,'-i',base/'assets/narration.wav','-i',base/'assets/music.m4a','-filter_complex','[1:a]pan=stereo|c0=c0|c1=c0[voice];[2:a]volume=0.80[bed];[voice][bed]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.91:level=false:latency=true[mix]','-map','0:v:0','-map','[mix]','-c:v','copy','-c:a','aac','-b:a','256k',src],check=True)
c=json.loads((base/'cuts.json').read_text())
def stamp(v):return f'00:{v//60000:02}:{v//1000%60:02},{v%1000:03}'
def millis(t):
 h,m,s,ms=map(int,re.split('[:,]',t));return ((h*60+m)*60+s)*1000+ms
labels={0: 'Caldova and the duplicate receipt', 3: 'Aisha and Kim need a release decision', 5: 'Personal agents and the shared Copilot Harness', 8: 'Aisha approves a read', 10: 'Fabric Lakehouse and release metadata', 13: 'Fabric IQ ontology and relationships', 16: 'Eventhouse and role-specific routes', 19: 'Aisha checks the proposed fix in Azure DevOps', 22: 'Kim reviews product acceptance', 25: 'Scope of the Confluence examples', 26: 'Can the team improve the next review?', 27: 'Foundry Agent Optimizer on Checkout traces', 29: 'Findings from the developer review', 30: 'Active skill and proposed changes', 34: 'Security checks and the scope conflict', 36: 'The human decision in GitHub and Foundry', 38: 'What Aisha and Kim still need to do'}
def export(name,title,first,last):
 st=round(c[first]*30)/30;en=round(c[last]*30)/30;d=en-st
 start=round(st*1000);end=round(en*1000)
 f=base.parent/(name+'.en.srt');chapters=base/(name+'.chapters.txt')
 if first:
  captions=[]
  for item in (base.parent/'Caldova-Checkout.en.srt').read_text().strip().split('\n\n'):
   n,t,caption=item.split('\n',2)
   a,b=map(millis,t.split(' --> '))
   if start<=a<end:captions.append(str(len(captions)+1)+'\n'+stamp(a-start)+' --> '+stamp(min(b,end)-start)+'\n'+caption)
  f.write_text('\n\n'.join(captions)+'\n')
 with chapters.open('w') as h:
  print(';FFMETADATA1\ntitle='+title+'\ncomment=Synthetic Caldova proof of concept. Filaments by Scott Buckley, CC BY 4.0, www.scottbuckley.com.au. Mixed, trimmed and faded.',file=h)
  ids=[i for i in labels if first<=i<last]+[last]
  for i,j in zip(ids,ids[1:]):
   a=0 if i==first else round(c[i]*1000)-start;b=end-start if j==last else round(c[j]*1000)-start
   print(f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={a}\nEND={b}\ntitle={labels[i]}',file=h)
 if not src.exists():return
 seek=['-ss',str(st),'-t',str(d)] if first else []
 enc=['-af',f'volume=-1.8dB,afade=t=in:d=0.42,afade=t=out:st={d-1.56}:d=1.56','-c:a','aac','-b:a','224k','-c:v','libx264','-crf','14','-preset','veryfast','-pix_fmt','yuv420p'] if first else ['-c:v','copy','-c:a','copy']
 sp.run(['ffmpeg','-v','error','-y',*seek,'-i',src,'-i',f,'-i',chapters,'-map','0:v:0','-map','0:a:0','-map','1:s:0','-map_chapters','2','-map_metadata','2',*enc,'-metadata:s:s:0','language=eng','-metadata:s:a:0','language=eng','-c:s','mov_text','-movflags','+faststart',base.parent/(name+'.mp4')],check=True)
export('Caldova-Checkout','Caldova | Can we ship Checkout?',0,40)
export('Caldova-Optimizer','Caldova | Checkout traces and skill review',26,40)
