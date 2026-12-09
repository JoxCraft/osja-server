export const icons={
 swords:'<path d="m4 3 9 9-2 2-9-9V2h3ZM20 3l-9 9 2 2 9-9V2h-3ZM8 12l4 4m-7 3 3-3m8-4-4 4m7 3-3-3M4 20l-1 1m17-1 1 1"/>',
 cards:'<rect x="7" y="4" width="13" height="17" rx="2"/><path d="M4 18 2 5a2 2 0 0 1 2-2l9-1m1 6 3 4-3 4-3-4Z"/>',
 book:'<path d="M12 5C8 2 4 3 2 4v15c4-2 7-1 10 1 3-2 6-3 10-1V4c-4-2-7-1-10 1Zm0 0v15"/>',
 sound:'<path d="m11 4-6 5H2v6h3l6 5Zm4 4a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>',
 settings:'<path d="m9 3 1-2h4l1 2 3 2 2 1-1 4v4l1 4-2 1-3 2-1 2h-4l-1-2-3-2-2-1 1-4v-4L4 6l2-1Z"/><circle cx="12" cy="12" r="3"/>',
 users:'<circle cx="9" cy="8" r="3"/><path d="M3 20v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6m2 3a5 5 0 0 1 3 5"/>',
 training:'<path d="m14 3 7 7-7 7M3 7l7 7m-6 4 5-5m1 9 12-12M3 3l3 3"/>',
 info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.1"/>',
 bolt:'<path d="m13 2-9 12h7l-1 8 10-13h-7Z"/>',
 pass:'<path d="M5 5h14v14H5Z"/><path d="m9 9 4 3-4 3m7-7v8"/>',
 search:'<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
 close:'<path d="m5 5 14 14M19 5 5 19"/>',
 check:'<path d="m4 12 5 5L20 6"/>',
 copy:'<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',
 shield:'<path d="m12 2 9 4v6c0 5-9 10-9 10S3 17 3 12V6Z"/>',
 eye:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>'
};
export const icon=(name)=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]||icons.bolt}</svg>`;
export function family(name,keywords=[]) {
  if(/Heil|Leben|Horizont|gut|Chance|Opfer|Neu geboren/.test(name))return 'life';
  if(/Konter|Wünsche|voraus|extra|Schild|Wand|normal/.test(name))return 'guard';
  if(/Zauber|Magie|Prestige|Gedanken|Auge|geheim/.test(name))return 'arcane';
  if(/Tier|Karnickel|Baum|Zell/.test(name))return 'summon';
  if(/Feuer|Wut|Training|Ritual|Seelen/.test(name))return 'fire';
  if(keywords.includes('Passiv')||/Vorbereit|Schnell|Ruhe|Sturm|Wiese/.test(name))return 'utility';
  return 'steel';
}
const colors={steel:['#cbb28a','#8e7658'],life:['#afd89b','#497750'],guard:['#9abcc9','#4f7787'],arcane:['#b8a2d4','#715a92'],summon:['#beca8c','#72834b'],fire:['#d4a080','#9f5b41'],utility:['#d1c389','#8e8050']};
export function art(name,keywords=[],uid='a'){
  const f=family(name,keywords),[light,dark]=colors[f],id='g'+uid;
  let shape='';
  if(f==='steel')shape=/Messer|Verrat/.test(name)?'<path d="m94 16 15 66-15 17-15-17Z" fill="url(#metal)"/><path d="M94 20v75" stroke="#fff4d8"/><path d="M70 97h48v6H70Z" fill="#94764c"/><path d="M88 103h12v29H88Z" fill="#584b36"/><circle cx="94" cy="132" r="5" fill="#bc9c66"/>':'<g transform="rotate(32 96 77)"><path d="m96 6 12 20-4 66H88l-4-66Z" fill="url(#metal)"/><path d="M96 9v83" stroke="#f7edce"/><path d="M70 92h52l-5 9H75Z" fill="#a68753"/><path d="M89 100h14v33H89Z" fill="#68513c"/><path d="M89 108h14m-14 8h14m-14 8h14" stroke="#c4a06b"/><path d="m96 133 8 6-8 7-8-7Z" fill="#b99a61"/></g>';
  if(f==='guard')shape=/Konter|Wünsche|voraus|extra/.test(name)?'<path d="M118 36c-32-20-64 4-58 35" fill="none" stroke="url(#metal)" stroke-width="7"/><path d="m47 59 14 22 17-22" fill="none" stroke="url(#metal)" stroke-width="6"/><path d="M71 112c32 20 64-4 58-35" fill="none" stroke="url(#metal)" stroke-width="7"/><path d="m142 88-14-22-17 22" fill="none" stroke="url(#metal)" stroke-width="6"/><path d="m95 59 12 18-12 18-12-18Z" fill="'+light+'"/>':'<path d="m96 20 42 17v38c0 32-42 56-42 56S54 107 54 75V37Z" fill="'+dark+'" stroke="'+light+'" stroke-width="3"/><path d="m96 31 31 13v31c0 22-31 43-31 43S65 97 65 75V44Z" fill="none" stroke="'+light+'" opacity=".55"/><path d="m96 47 10 25-10 25-10-25Z" fill="'+light+'"/>';
  if(f==='life')shape='<g fill="none" stroke="'+light+'"><path d="M96 118V63m0 22C70 91 61 74 64 61c18-2 30 3 32 24Zm0-17c24 6 36-9 33-24-20-1-30 6-33 24Z" stroke-width="3"/><path d="M96 103c-20 1-32-8-33-21 21-1 31 6 33 21Zm0-6c22 3 35-5 38-20-23-3-34 7-38 20Z" stroke-width="2"/><path d="m96 22 5 14 14 5-14 5-5 14-5-14-14-5 14-5Z" fill="'+light+'" stroke-width="1"/></g><ellipse cx="96" cy="123" rx="30" ry="6" fill="'+dark+'" opacity=".6"/>';
  if(f==='arcane')shape='<circle cx="96" cy="76" r="34" fill="'+dark+'" opacity=".45"/><path d="M44 76s20-32 52-32 52 32 52 32-20 32-52 32-52-32-52-32Z" fill="none" stroke="'+light+'" stroke-width="2"/><path d="m96 48 18 28-18 28-18-28Z" fill="'+light+'"/><circle cx="96" cy="76" r="7" fill="'+dark+'"/><path d="M96 20v13m0 87v13m-53-98 9 9m89-9-9 9M43 117l9-9m89 9-9-9" stroke="'+light+'" stroke-width="2"/>';
  if(f==='summon')shape=/Baum/.test(name)?'<path d="M96 125V55m0 35L69 66m27 10 26-23" stroke="'+light+'" stroke-width="6"/><path d="m96 17 37 43-12 4 19 29H52l20-29-12-4Z" fill="'+dark+'" stroke="'+light+'" stroke-width="2"/><path d="M96 55v48" stroke="'+light+'" stroke-width="4"/>':'<path d="M66 91c-18-23-1-42 12-39-5-38 9-43 16-5 9-38 25-31 16 6 27 3 31 31 15 47-7 24-53 28-59-9Z" fill="'+dark+'" stroke="'+light+'" stroke-width="2"/><circle cx="84" cy="76" r="3" fill="'+light+'"/><circle cx="109" cy="76" r="3" fill="'+light+'"/><path d="m91 88 6 6 6-6" fill="'+light+'"/><path d="M70 118h54" stroke="'+light+'" stroke-width="2"/>';
  if(f==='fire')shape='<path d="M100 16c7 31 35 39 35 70 0 25-17 43-39 43-23 0-40-18-40-40 0-20 12-34 23-45-1 17 2 23 8 26 9-19 2-33 13-54Z" fill="'+dark+'" stroke="'+light+'" stroke-width="2"/><path d="M99 62c0 26 18 27 18 43 0 13-9 22-21 22s-21-9-21-21c0-15 19-25 24-44Z" fill="'+light+'"/>';
  if(f==='utility')shape='<path d="m96 20 15 34 36 7-26 27 3 38-28-19-28 19 3-38-26-27 36-7Z" fill="'+dark+'" stroke="'+light+'" stroke-width="2"/><path d="m96 44 8 26 24 5-18 17 2 18-16-12-16 12 2-18-18-17 24-5Z" fill="none" stroke="'+light+'"/><circle cx="96" cy="79" r="7" fill="'+light+'"/>';
  return `<svg class="ability-art art-${f}" viewBox="0 0 192 152" aria-hidden="true"><defs><radialGradient id="${id}"><stop stop-color="${dark}" stop-opacity=".35"/><stop offset="1" stop-color="${dark}" stop-opacity="0"/></radialGradient><linearGradient id="metal"><stop stop-color="#e0d2b2"/><stop offset=".46" stop-color="#b9aa89"/><stop offset=".5" stop-color="#756b56"/><stop offset="1" stop-color="#cbbf9e"/></linearGradient></defs><ellipse cx="96" cy="78" rx="91" ry="76" fill="url(#${id})"/><g fill="none" stroke="${light}" stroke-width=".65" opacity=".21"><circle cx="96" cy="77" r="56"/><circle cx="96" cy="77" r="64"/><path d="M25 77h142M96 6v142m-50-121 100 100m-100 0 100-100"/><path d="m96 13 55 96H41Z"/></g><g stroke-linejoin="round">${shape}</g><g fill="${light}" opacity=".7"><path d="m37 33 2 4 4 2-4 2-2 4-2-4-4-2 4-2Zm117 72 2 4 4 2-4 2-2 4-2-4-4-2 4-2Z"/><circle cx="146" cy="31" r="1.2"/><circle cx="41" cy="115" r="1.2"/></g></svg>`;
}
export function portrait(enemy=false){return `<svg viewBox="0 0 80 80" aria-hidden="true"><defs><linearGradient id="p${enemy}"><stop stop-color="${enemy?'#946956':'#758c66'}"/><stop offset="1" stop-color="#1d2b22"/></linearGradient></defs><path d="m40 4 29 18v36L40 76 11 58V22Z" fill="url(#p${enemy})"/><path d="M19 58c2-16 6-37 21-42 15 5 19 26 21 42l-21 12Z" fill="#19231f"/><path d="m28 39 12-16 12 16-4 20H32Z" fill="${enemy?'#ac8a72':'#a7ba93'}"/><path d="m28 39 12 8 12-8-12-16Z" fill="${enemy?'#795d51':'#657759'}"/><path d="m31 44 6 2m6 0 6-2" stroke="#e5e5bb" stroke-width="2"/><path d="m36 55 4 2 4-2" fill="none" stroke="#273329"/><path d="M18 61 31 52l9 15 9-15 13 9-22 12Z" fill="#26362c" stroke="${enemy?'#b18d73':'#a6bf88'}" stroke-width=".8"/></svg>`;}
