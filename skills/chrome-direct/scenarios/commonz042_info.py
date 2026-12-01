import re,os,shlex
import sys
i=open(os.path.expanduser(sys.argv[1] if len(sys.argv)>1 else '~/Documents/oguri-works/개인정보.md')).read()
print('NM='+shlex.quote(re.search(r"- 이름:\s*(\S+)",i).group(1)))
print('PH='+re.search(r"01\d-\d{3,4}-\d{4}",i).group(0).replace('-',''))
m=re.search(r"- 이메일:[ \t]*(\S+@\S+)",i); print('EM='+shlex.quote(m.group(1) if m else ''))
m=re.search(r"- 성별:[ \t]*(\S)",i); print('SX='+shlex.quote({'남':'남성','여':'여성'}.get(m.group(1),'') if m else ''))
m=re.search(r"생년월일:[ \t]*(\d{4})",i); import datetime; print('AG='+shlex.quote(f"{(datetime.date.today().year-int(m.group(1)))//10*10}대" if m else ''))
