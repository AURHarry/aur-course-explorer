import re, subprocess, sys, json, csv
from pathlib import Path
areas={'Art History','Archaeology & Classics','Business Administration','Communication and Digital Media','English Writing, Literature, and Publishing','Fine Arts','Film','International Relations','Italian Studies and Modern Languages','Mathematics & Science','Psychology'}
header=re.compile(r'^([A-Z]+ \d{3})\s+([A-Z])?\s*(\d+\.\d+)\s+(.+)$')
schedule=re.compile(r'(.*?)\s+(Mon|Tue|Wed|Thu|Fri)((?:\s*(?:Mon|Tue|Wed|Thu|Fri))*)\s+(\d\d:\d\d [AP]M)\s+(\d\d:\d\d [AP]M)\s+(\d\d/\d\d/\d{4})\s+(\d\d/\d\d/\d{4})(.*)')
def extract(path,session):
 raw=subprocess.check_output(['pdftotext','-layout',str(path),'-'],text=True); result=[]
 for page,body in enumerate(raw.split('\f'),1):
  if not body.strip(): continue
  body=body.split('Room',1)[1].split('Schedule Key',1)[0]; blocks=re.split(r'\n[ \t]*\n+',body); area=subject=None
  for block in blocks:
   lines=[l.strip() for l in block.splitlines() if l.strip() and l.strip() not in ('>','a>')]
   if not lines: continue
   # blocks alternate header/schedule and description; headings precede headers
   for i,line in enumerate(lines):
    m=header.match(line)
    if m:
     code,section,credits,title=m.groups(); onsite=title.endswith('On site'); title=re.sub(r'\s+On site$','',title); title=re.sub(r'\s+',' ',title)
     s=schedule.fullmatch(' '.join(lines[i+1:])); assert s,(code,lines)
     prof,day,days,start,end,beg,finish,loc=s.groups(); result.append(dict(session=session,area=area,subject=subject,code=code,section=section or '',credits=float(credits),title=title,professor=prof.strip(),days=' '.join(re.findall('Mon|Tue|Wed|Thu|Fri',day+days)),start_time=start,end_time=end,start_date=beg,end_date=finish,location=loc.strip(),on_site=onsite,description='',source_page=page)); break
    if line in areas: area=line; subject=line
    else: subject=line
   else:
    # descriptions always start in separate block, not headings
    if result and not result[-1]['description'] and len(' '.join(lines))>60:
     result[-1]['description']=' '.join(lines)
     # restore headings after description processing
     area=result[-1]['area']; subject=result[-1]['subject']
 return result
if __name__=='__main__':
 data=extract(sys.argv[1],'Summer I')+extract(sys.argv[2],'Summer II'); assert all(r['description'] and r['area'] for r in data),[(r['code'],r['area'],r['description'][:20]) for r in data]; out=Path(sys.argv[3] if len(sys.argv)>3 else '.'); out.mkdir(exist_ok=True,parents=True); (out/'summer_courses.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));
 with (out/'summer_courses.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=data[0].keys()); w.writeheader(); w.writerows(data)
 print(len(data)); print('\n'.join(f"{r['session']} {r['code']} {r['area']} / {r['subject']} | {r['professor']} | {r['description'][:45]}" for r in data))
