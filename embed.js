(() => {
  'use strict';
  const script = document.currentScript;
  const base = new URL('.', script.src);
  const source = new URL('summer_courses.json', base);
  const css = new URL('embed.css', base);
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
  const str = v => String(v ?? '');
  const time = r => { const t = str(r.start_time); return !t || /^00:00/.test(t) ? 'To be announced' : /AM$/i.test(t) ? 'Morning' : 'Afternoon'; };
  const level = r => { const m = str(r.code).match(/\d{3}/); return m ? m[0][0] + '00' : ''; };
  const get = async url => { const res = await fetch(url, {cache:'no-cache', credentials:'omit'}); if (!res.ok) throw Error(`HTTP ${res.status}`); return res.json(); };
  let data;
  function mount(host) {
    if (host.shadowRoot) return;
    const root = host.attachShadow({mode:'open'});
    const sheet = el('link'); sheet.rel='stylesheet'; sheet.href=css.href; root.append(sheet);
    const wrap = el('section', null, 'explorer'); wrap.setAttribute('aria-label','AUR summer course explorer'); root.append(wrap);
    const status = el('p','Loading courses…','status'); status.setAttribute('role','status'); wrap.append(status);
    const fallback = () => { const a=el('a','Open the standalone course directory'); a.href=base.href; return a; };
    data ||= Promise.all([get(source),get(new URL('embed-meta.json',base)).catch(()=>null)]);
    data.then(([rows,meta]) => {
      if (!Array.isArray(rows) || !rows.length || !rows.every(r => r && typeof r.code==='string' && typeof r.title==='string')) throw Error('Invalid course feed');
      const filters = el('div',null,'filters'); wrap.insertBefore(filters,status);
      function control(label, input) { const l=el('label',label); l.append(input); filters.append(l); return input; }
      const q=el('input'); q.type='search'; q.placeholder='Title, code, professor…'; control('Search courses',q);
      function select(label, all, values) { const s=el('select'); s.add(new Option(all,'')); values.forEach(v=>s.add(new Option(v,v))); return control(label,s); }
      const unique=k=>[...new Set(rows.map(r=>str(r[k])).filter(Boolean))].sort();
      const session=select('Session','All sessions',unique('session'));
      const area=select('Academic area','All areas',unique('area'));
      const times=select('Class time','All times',['Morning','Afternoon','To be announced']);
      const levels=select('Course level','All levels',[...new Set(rows.map(level).filter(Boolean))].sort());
      const defaults=[host.dataset.session||'',host.dataset.area||''];
      session.value=defaults[0]; area.value=defaults[1];
      const reset=el('button','Clear filters'); reset.type='button'; filters.append(reset);
      const results=el('div'); wrap.append(results);
      const updated = meta?.updated
  ? new Date(meta.updated).toLocaleString('en-US', {
      timeZone: 'Europe/Rome',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZoneName: 'short'
    })
  : '';

const footer = el('p',
  `Course information last synchronized with Jenzabar: ${updated || 'Unavailable'}. All course offerings are subject to change.`,
  'footer'
);
wrap.append(footer);
      function render(){
        const term=q.value.trim().toLowerCase();
        const found=rows.filter(r=>(!term||Object.values(r).join(' ').toLowerCase().includes(term))&&(!session.value||r.session===session.value)&&(!area.value||r.area===area.value)&&(!times.value||time(r)===times.value)&&(!levels.value||level(r)===levels.value));
        status.textContent=`${found.length} course section${found.length===1?'':'s'} found`;
        results.replaceChildren();
        if(!found.length) results.append(el('p','No matching courses. Try changing your filters.'));
        for(const r of found){
          const card=el('article');
          card.append(el('div',`${str(r.session)} · ${str(r.area)} · ${str(r.credits)} credits${r.on_site?' · On-site':''}`,'tag'));
          card.append(el('h3',`${r.code}${r.section?' '+r.section:''} — ${r.title}`));
          const professor=str(r.professor).replace(/^\s*\.\s*/,'').trim();
          card.append(el('p',!professor||professor==='TBA'?'To be announced':professor));
          card.append(el('small',`${str(r.days)} · ${time(r)==='To be announced'?'Time to be announced':str(r.start_time)+'–'+str(r.end_time)}${r.location?' · '+r.location:''}`));
          const details=el('details'); details.append(el('summary','Course description and requirements'),el('p',str(r.description))); card.append(details); results.append(card);
        }
      }
      [q,session,area,times,levels].forEach(c=>c.addEventListener('input',render));
      reset.addEventListener('click',()=>{[q,session,area,times,levels].forEach(c=>c.value=''); render();}); render();
    }).catch(()=>{status.textContent='Course listings are temporarily unavailable. '; status.append(fallback());});
  }
  function init(){ document.querySelectorAll('.aur-course-explorer, #aur-course-explorer').forEach(mount); }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',init,{once:true}); else init();
})();
