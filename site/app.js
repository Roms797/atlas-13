(function(){
"use strict";
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl = u => (typeof u === "string" && /^https:\/\//i.test(u)) ? u : "";
const enc = encodeURIComponent;
const YEAR = new Date().getFullYear();
const REPERAGES_URL = "https://claude.ai/artifact/MXW2BioQS6eiej9KyiRjK8";
const titleCase = s => String(s||"").toLowerCase().replace(/(^|[\s\-'’])([a-zà-ÿ])/g,(m,a,b)=>a+b.toUpperCase());
const fmtNum = n => (n===""||n==null||isNaN(n)) ? "" : Number(n).toLocaleString("fr-FR");
const fmtEur = n => (n==null||isNaN(n)) ? "" : Number(n).toLocaleString("fr-FR",{maximumFractionDigits:0})+" €";
const fmtDate = d => { if(!d) return ""; const x=new Date(String(d).slice(0,10)); return isNaN(x)?esc(d):x.toLocaleDateString("fr-FR",{day:"numeric",month:"short",year:"numeric"}); };
function toast(m){ const t=$("#toast"); t.textContent=m; t.classList.add("show"); clearTimeout(toast.t); toast.t=setTimeout(()=>t.classList.remove("show"),2600); }
const store = { get(k){ try{ return localStorage.getItem(k); }catch(e){ return null; } }, set(k,v){ try{ localStorage.setItem(k,v); }catch(e){} }, del(k){ try{ localStorage.removeItem(k); }catch(e){} } };

/* ---------- Référentiels ---------- */
const NAF = {"47.11":"Supérette, alimentation générale","47.19":"Bazar, magasin non spécialisé","47.21":"Primeur","47.22":"Boucherie","47.23":"Poissonnerie","47.24":"Boulangerie, pâtisserie","47.25":"Cave, boissons","47.26":"Tabac","47.29":"Épicerie spécialisée","47.30":"Station-service","47.41":"Informatique","47.42":"Téléphonie","47.43":"Audio, vidéo","47.51":"Textiles","47.52":"Bricolage, quincaillerie","47.53":"Tapis, papiers peints","47.54":"Électroménager","47.59":"Meubles, décoration","47.61":"Librairie","47.62":"Presse, papeterie","47.63":"Musique, vidéo","47.64":"Articles de sport","47.65":"Jouets","47.71":"Habillement","47.72":"Chaussures, maroquinerie","47.73":"Pharmacie","47.74":"Orthopédie, médical","47.75":"Parfumerie, cosmétiques","47.76":"Fleurs, jardinerie, animalerie","47.77":"Horlogerie, bijouterie","47.78":"Optique, autres commerces","47.79":"Occasion, brocante","47.81":"Commerce alimentaire sur marché","56.10A":"Restaurant","56.10B":"Cafétéria","56.10C":"Restauration rapide","56.30":"Bar, café","96.02A":"Coiffure","96.02B":"Institut de beauté","96.04":"Bien-être, spa","96.09":"Autres services à la personne","95.21":"Réparation électronique","95.22":"Réparation électroménager","95.23":"Cordonnerie","95.24":"Réparation de meubles","95.25":"Réparation horlogerie","95.29":"Retouches, réparations","77.21":"Location d'articles de loisirs","77.22":"Location de vidéos","77.29":"Location de biens","68.31":"Agence immobilière","79.11":"Agence de voyages","79.12":"Voyagiste","66.22":"Agence d'assurance","64.19":"Agence bancaire","45.11":"Vente automobile","45.32":"Pièces auto","74.20":"Photographe","86.23":"Cabinet dentaire","75.00":"Vétérinaire"};
const nafLabel = c => { c=String(c||""); return NAF[c] || NAF[c.slice(0,6)] || NAF[c.slice(0,5)] || (c?"Activité "+c:"Activité inconnue"); };
const nafGroup = c => { c=String(c||""); if(/^(47\.11|47\.2|47\.81)/.test(c)) return "alim"; if(/^47\./.test(c)) return "nonalim"; if(/^56\./.test(c)) return "resto"; return "services"; };
const PTYPES = ["SCI familiale","SCI","Foncière / investisseur privé","Institutionnel (assureur, SCPI, OPCI…)","Collectivité / bailleur public","Bailleur social (HLM)","Société"];
const prioOf = s => s>=8 ? ["hi","Priorité haute"] : s>=5 ? ["mid","Priorité moyenne"] : ["lo","Priorité basse"];
const procType = p => { p=String(p||""); return /liquidation/i.test(p)?"lj":/redressement/i.test(p)?"rj":/sauvegarde/i.test(p)?"sauv":"autre"; };
const procCls = p => ({lj:"crit",rj:"crit",sauv:"warn"})[procType(p)] || "mid";
function communeOfInsee(insee, fallback){ const m=/^132(0[1-9]|1[0-6])$/.exec(String(insee||"")); if(m){ const n=parseInt(m[1],10); return `Marseille ${n}${n===1?"er":"e"}`; } return titleCase(fallback||""); }
const parcText = (p, commune) => p ? `${communeOfInsee(p.insee, commune)} – section ${p.section} n° ${p.numero}${p.prefixe&&p.prefixe!=="000"?` (préfixe ${p.prefixe})`:""}` : "";

/* ---------- Liens ---------- */
const L_ = {
  sv: (lat,lon,addr) => (lat&&lon) ? `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat},${lon}` : `https://www.google.com/maps/search/?api=1&query=${enc(addr)}`,
  gp: (lat,lon) => `https://www.geoportail.gouv.fr/carte?c=${lon},${lat}&z=19&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&l1=CADASTRALPARCELS.PARCELLAIRE_EXPRESS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes`,
  siren: s => `https://annuaire-entreprises.data.gouv.fr/entreprise/${enc(s)}`,
  siret: s => `https://annuaire-entreprises.data.gouv.fr/etablissement/${enc(s)}`,
  pappersImmo: () => `https://immobilier.pappers.fr/`
};
const lk = (href,label) => href ? `<a class="btn sm" href="${esc(href)}" target="_blank" rel="noopener">${esc(label)} ↗</a>` : "";

/* ---------- Carte ---------- */
const map = L.map("map", {preferCanvas:true, zoomControl:false}).setView([43.45, 5.25], 10);
L.control.zoom({position:"bottomright"}).addTo(map);
L.control.scale({imperial:false, position:"bottomright"}).addTo(map);
const wmts = (layer, fmt, style, opts) => L.tileLayer(
  `https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=${layer}&STYLE=${enc(style||"normal")}&TILEMATRIXSET=PM&FORMAT=${enc(fmt)}&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}`,
  Object.assign({maxZoom:20, attribution:'&copy; <a href="https://www.ign.fr/" target="_blank" rel="noopener">IGN</a> Géoplateforme'}, opts||{}));
const fonds = {
  "Photo aérienne IGN": wmts("ORTHOIMAGERY.ORTHOPHOTOS","image/jpeg","normal",{maxNativeZoom:19}),
  "Plan IGN": wmts("GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2","image/png","normal",{maxNativeZoom:19}),
  "OpenStreetMap": L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:20,maxNativeZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>'})
};
const cadastre = wmts("CADASTRALPARCELS.PARCELLAIRE_EXPRESS","image/png","PCI vecteur",{maxNativeZoom:19, minZoom:14, opacity:.9});
const savedFond = store.get("atlas-fond");
(fonds[savedFond] || fonds["Plan IGN"]).addTo(map);
if (store.get("atlas-cadastre")==="1") cadastre.addTo(map);
L.control.layers(fonds, {"Cadastre (à partir du zoom 14)": cadastre}, {position:"topright", collapsed: window.innerWidth<760}).addTo(map);
map.on("baselayerchange", e=>store.set("atlas-fond", e.name));
map.on("overlayadd", e=>{ if(e.layer===cadastre){ store.set("atlas-cadastre","1"); if(map.getZoom()<14) toast("Zoomez pour voir le cadastre"); }});
map.on("overlayremove", e=>{ if(e.layer===cadastre) store.set("atlas-cadastre","0"); });

const clusterOpts = {chunkedLoading:true, maxClusterRadius:45, disableClusteringAtZoom:17, showCoverageOnHover:false, spiderfyOnMaxZoom:true};
const G = { vac: L.markerClusterGroup(clusterOpts), proc: L.markerClusterGroup(Object.assign({}, clusterOpts, {maxClusterRadius:35})), permis: L.layerGroup() };
let parcelLayer = null;

/* ---------- Données ---------- */
const D = { vac:[], proc:[], permis:[], genere:"", dep:"", deps:[] };
const norm = t => String(t||"").normalize("NFD").replace(/[̀-ͯ]/g,"").replace(/\s+/g," ").trim().toLowerCase();
const F = { q:"", commune:"", ptype:"", age:"0", smin:"", smax:"", ferme:"", prio:"", act:"", proc:"", permis:"" };
try { Object.assign(F, JSON.parse(store.get("atlas-filtres")||"{}")); } catch(e){}

/* Surfaces des locaux : DPE tertiaires à l'adresse, sinon surface vendue à la même adresse exacte. */
function surfaces(o){
  const sl=o.surface_local;
  if (sl && sl.locaux && sl.locaux.length) return sl.locaux.map(r=>r.m2);
  if (o.dvf && o.dvf.surface && !o.dvf.approx) return [o.dvf.surface];
  return [];
}
function surfOk(o){
  if (F.smin==="" && F.smax==="") return true;
  return surfaces(o).some(x => (F.smin===""||x>=+F.smin) && (F.smax===""||x<=+F.smax));
}
function surfText(o){
  const sl=o.surface_local;
  if (sl && sl.locaux && sl.locaux.length){
    const parts=sl.locaux.map(r=>`${fmtNum(r.m2)} m²${r.activite?` (${r.activite.toLowerCase()})`:""}${r.date?`, DPE du ${fmtDate(r.date)}`:""}`);
    return (sl.locaux.length>1?"Plusieurs locaux diagnostiqués : ":"")+parts.join(" ; ")+(sl.approx?" – adresse rapprochée, à vérifier":"");
  }
  if (o.dvf && o.dvf.surface && !o.dvf.approx) return `${fmtNum(o.dvf.surface)} m² (surface vendue le ${fmtDate(o.dvf.date)})`;
  return "";
}
function vacOk(v){
  const p=v.proprietaires&&v.proprietaires[0];
  if (F.commune && titleCase(v.commune)!==F.commune) return false;
  if (F.ptype){ if(F.ptype==="__any"){ if(!p) return false; } else if(!p || p.type!==F.ptype) return false; }
  if (+F.age>0 && !(v.age_gerant>=+F.age)) return false;
  if (!surfOk(v)) return false;
  if (F.ferme){ const lim=new Date(Date.now()-(+F.ferme)*30.4*864e5).toISOString().slice(0,10); if(!((v.dernier.fermeture||"")>=lim)) return false; }
  if (F.act && nafGroup(v.dernier.naf)!==F.act) return false;
  if (F.prio==="hi" && v.score<8) return false; if (F.prio==="mid" && v.score<5) return false;
  if (F.proc){ const pr=v.procedure; if(!pr) return false; if(F.proc==="lj" ? !pr.liquidation : pr.liquidation) return false; }
  if (F.permis) return false;
  if (F.q){ const hay=[v.adresse,v.commune,v.cp,v.dernier.nom,nafLabel(v.dernier.naf),...(v.proprietaires||[]).map(o=>o.nom+" "+(o.gerant&&o.gerant.nom||""))].join(" "); if(!norm(hay).includes(norm(F.q))) return false; }
  return true;
}
function procOk(o){
  if (F.commune && titleCase(o.commune)!==F.commune) return false;
  if (F.proc && procType(o.procedure)!==F.proc) return false;
  if (F.act && nafGroup(o.naf)!==F.act) return false;
  if (F.ptype || +F.age>0 || F.ferme || F.prio || F.permis) return false;
  if (!surfOk(o)) return false;
  if (F.q){ const hay=[o.nom,o.exploitant,o.adresse,o.commune,nafLabel(o.naf),o.mandataire,o.tribunal].join(" "); if(!norm(hay).includes(norm(F.q))) return false; }
  return true;
}
function permisOk(o){
  if (F.commune && titleCase(o.commune)!==F.commune) return false;
  if (F.permis==="ns" && !o.non_sorti) return false;
  if (F.smin!=="" && !(o.surf_commerce>=+F.smin)) return false;
  if (F.smax!=="" && !(o.surf_commerce<=+F.smax)) return false;
  if (F.act || F.ptype || +F.age>0 || F.ferme || F.prio || F.proc) return false;
  if (F.q){ const hay=[o.adresse,o.commune,o.demandeur,o.nature].join(" "); if(!norm(hay).includes(norm(F.q))) return false; }
  return true;
}
const vacColor = v => ({hi:"#F2C230", mid:"#1F7A8C", lo:"#8A9A95"})[prioOf(v.score)[0]];
let selected = null;

function mk(latlng, color, r, kind, obj){
  const m = L.circleMarker(latlng, {radius:r, color:"rgba(20,32,28,.75)", weight:1.5, fillColor:color, fillOpacity:.95});
  m.on("click", ()=>openDetail(kind, obj));
  obj._m = m; return m;
}
function rebuild(){
  G.vac.clearLayers(); G.proc.clearLayers(); G.permis.clearLayers();
  const vac=D.vac.filter(v=>v.lat&&v.lon&&vacOk(v));
  G.vac.addLayers(vac.map(v=>mk([v.lat,v.lon], vacColor(v), v.score>=8?8:6, "vac", v)));
  G.proc.addLayers(D.proc.filter(o=>o.lat&&o.lon&&procOk(o)).map(o=>mk([o.lat,o.lon], "#C0392B", 6, "proc", o)));
  D.permis.filter(o=>o.lat&&o.lon&&permisOk(o)).forEach(o=>mk([o.lat,o.lon], o.non_sorti?"#E07B00":"#6D4AA3", 6, "permis", o).addTo(G.permis));
  $("#n-vac").textContent = fmtNum(vac.length);
  $("#n-proc").textContent = fmtNum(G.proc.getLayers().length);
  $("#n-permis").textContent = fmtNum(G.permis.getLayers().length);
  renderList();
}
function visibleItems(){
  const b=map.getBounds(); const out=[];
  if (map.hasLayer(G.vac)) D.vac.forEach(v=>{ if(v.lat&&v.lon&&b.contains([v.lat,v.lon])&&vacOk(v)) out.push(["vac",v]); });
  if (map.hasLayer(G.proc)) D.proc.forEach(o=>{ if(o.lat&&o.lon&&b.contains([o.lat,o.lon])&&procOk(o)) out.push(["proc",o]); });
  if (map.hasLayer(G.permis)) D.permis.forEach(o=>{ if(o.lat&&o.lon&&b.contains([o.lat,o.lon])&&permisOk(o)) out.push(["permis",o]); });
  const rank = ([k,o]) => k==="vac" ? o.score*10 : k==="proc" ? 75 : (o.non_sorti?40:20);
  return out.sort((a,b)=>rank(b)-rank(a));
}
function renderList(){
  const items=visibleItems(); const shown=items.slice(0,120);
  $("#count").textContent = `${fmtNum(items.length)} résultat${items.length>1?"s":""}`;
  let ailleurs = 0;
  if (F.q){
    if (map.hasLayer(G.vac)) ailleurs += D.vac.filter(v=>v.lat&&v.lon&&vacOk(v)).length;
    if (map.hasLayer(G.proc)) ailleurs += D.proc.filter(o=>o.lat&&o.lon&&procOk(o)).length;
    if (map.hasLayer(G.permis)) ailleurs += D.permis.filter(o=>o.lat&&o.lon&&permisOk(o)).length;
    ailleurs -= items.length;
  }
  $("#list").innerHTML = shown.map(([k,o],i)=>{
    if (k==="vac"){ const p=o.proprietaires&&o.proprietaires[0];
      return `<button class="item" type="button" data-i="${i}"><span class="dot" style="background:${vacColor(o)}"></span><b>${esc(titleCase(o.adresse))}</b>${o.age_gerant>=60?`<span class="age">${o.age_gerant} ans</span>`:"<span></span>"}<span class="s">${esc(titleCase(o.commune))} · ${esc(o.dernier.nom||nafLabel(o.dernier.naf))} · fermé ${fmtDate(o.dernier.fermeture)}${surfaces(o).length?` · ${surfaces(o).map(fmtNum).join(" / ")} m²`:""}${p?` · ${esc(p.nom)}`:""}</span></button>`; }
    if (k==="proc") return `<button class="item" type="button" data-i="${i}"><span class="dot" style="background:#C0392B"></span><b>${esc(o.nom||o.exploitant)}</b><span></span><span class="s">${esc(titleCase(o.commune))} · ${esc(o.famille||"Procédure")} · ${fmtDate(o.date_jugement)}</span></button>`;
    return `<button class="item" type="button" data-i="${i}"><span class="dot" style="background:${o.non_sorti?"#E07B00":"#6D4AA3"}"></span><b>${esc(titleCase(o.adresse)||"Permis "+o.numero)}</b><span></span><span class="s">${esc(titleCase(o.commune))} · ${fmtNum(o.surf_commerce)} m² · ${o.non_sorti?"non sorti":esc(o.etat)}</span></button>`;
  }).join("") + (items.length>shown.length?`<div class="more">${fmtNum(items.length-shown.length)} autres : zoomez ou affinez les filtres.</div>`:"") + (ailleurs>0?`<div class="more">${fmtNum(ailleurs)} autre${ailleurs>1?"s":""} hors de la zone affichée : <button class="btn sm" type="button" data-voir-tout>Tout afficher</button></div>`:"") + (!items.length&&!ailleurs?`<div class="more">Aucun résultat dans cette zone. Dézoomez ou élargissez les filtres.</div>`:"");
  $("#list")._items = shown;
}
$("#list").addEventListener("click", e=>{
  if (e.target.closest("[data-voir-tout]")){
    const pts=[];
    if (map.hasLayer(G.vac)) D.vac.forEach(v=>{ if(v.lat&&v.lon&&vacOk(v)) pts.push([v.lat,v.lon]); });
    if (map.hasLayer(G.proc)) D.proc.forEach(o=>{ if(o.lat&&o.lon&&procOk(o)) pts.push([o.lat,o.lon]); });
    if (map.hasLayer(G.permis)) D.permis.forEach(o=>{ if(o.lat&&o.lon&&permisOk(o)) pts.push([o.lat,o.lon]); });
    if (pts.length) map.fitBounds(L.latLngBounds(pts).pad(0.05), {maxZoom:16});
    return;
  }
  const b=e.target.closest(".item"); if(!b) return; const [k,o]=$("#list")._items[+b.dataset.i];
  map.setView([o.lat,o.lon], Math.max(map.getZoom(),18)); openDetail(k,o);
});
let moveT=null; map.on("moveend", ()=>{ clearTimeout(moveT); moveT=setTimeout(renderList,120); });

/* ---------- Fiche ---------- */
function copyText(txt){
  if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(txt).then(()=>toast("Fiche copiée : collez-la dans vos repérages"), ()=>toast("Copie impossible sur ce navigateur"));
  toast("Copie impossible sur ce navigateur");
}
function vacFiche(v){
  const d=v.dernier||{}; const p=v.proprietaires&&v.proprietaires[0]; const g=p&&p.gerant;
  return [`${titleCase(v.adresse)}, ${v.cp} ${titleCase(v.commune)}`,
    `Dernier occupant : ${d.nom||nafLabel(d.naf)} (${nafLabel(d.naf)}), fermé le ${fmtDate(d.fermeture)}`,
    p?`Propriétaire : ${p.nom} (${p.type})${p.siren?", SIREN "+p.siren:""}${g&&g.nom?`, gérant ${g.nom}${v.age_gerant?` (${v.age_gerant} ans)`:""}`:""}`:"Propriétaire : non identifié (particulier probable)",
    surfText(v)?`Surface du local : ${surfText(v)}`:"",
    v.parcelle?`Parcelle : ${parcText(v.parcelle, v.commune)}`:"",
    v.dvf?`Dernière vente : ${fmtDate(v.dvf.date)}${v.dvf.prix?", "+fmtEur(v.dvf.prix):""}${v.dvf.surface?", "+fmtNum(v.dvf.surface)+" m²":""}`:"",
    v.procedure&&v.procedure.mandataire?`Mandataire judiciaire de l'ancien occupant : ${v.procedure.mandataire}`:""].filter(Boolean).join("\n");
}
function openDetail(kind, o){
  selected=o; const el=$("#detail"); let h="";
  const addr=`${titleCase(o.adresse)}, ${o.cp||""} ${titleCase(o.commune)}`;
  const sv=L_.sv(o.lat,o.lon,addr), gp=(o.lat&&o.lon)?L_.gp(o.lat,o.lon):"";
  if (kind==="vac"){
    const d=o.dernier||{}; const [pc,pl]=prioOf(o.score);
    const owners=(o.proprietaires||[]).map(p=>{ const g=p.gerant; const a=g&&g.annee?YEAR-g.annee:null;
      return `<div class="box"><span class="t">Propriétaire</span><b>${esc(p.nom)}</b><span>${esc(p.type)}${p.siren?` · <span style="font-family:var(--f-mono)">${esc(p.siren)}</span>`:""} · ${p.lots_rdc?`${p.lots_rdc} lot${p.lots_rdc>1?"s":""} en rez-de-chaussée`:`${p.lots} lot${p.lots>1?"s":""} dans l'immeuble`}</span>${g&&g.nom?`<span>Gérant ${esc(g.nom)}${a!=null?` · <span class="old">${a} ans</span>`:""}</span>`:""}<div class="links">${lk(p.siren?L_.siren(p.siren):"","Fiche société")}</div></div>`; }).join("")
      || `<div class="box"><span class="t">Propriétaire</span><span>Absent du fichier des sociétés : sans doute un particulier. Demandez un relevé de propriété avec la parcelle ci-dessous.</span></div>`;
    const lq=o.procedure;
    h=`<div class="d-head"><div><h2>${esc(titleCase(o.adresse))}</h2><div class="sub">${esc(o.cp)} ${esc(titleCase(o.commune))}</div></div><button class="btn sm x" type="button" data-close>Fermer</button></div>
    <div class="d-body">
      <div><span class="pill ${pc}">${pl}</span></div>
      <dl class="kv"><dt>Dernier occupant</dt><dd>${esc(d.nom||"Non renseigné")}</dd><dt>Activité</dt><dd>${esc(nafLabel(d.naf))}</dd><dt>Fermé le</dt><dd>${fmtDate(d.fermeture)}</dd>${d.ouverture?`<dt>Ouvert en</dt><dd>${esc(String(d.ouverture).slice(0,4))}</dd>`:""}${o.nb_fermetures>1?`<dt>Fermetures</dt><dd>${o.nb_fermetures} commerces à cette adresse</dd>`:""}
      ${o.parcelle?`<dt>Parcelle</dt><dd>${esc(parcText(o.parcelle,o.commune))}${o.parcelle.source==="cadastre"?' <span class="hint">(position, à vérifier)</span>':""}</dd>`:""}
      <dt>Surface du local</dt><dd>${esc(surfText(o)||"Inconnue (aucun DPE ni vente à cette adresse)")}</dd>
      ${o.dvf?`<dt>Dernière vente</dt><dd>${fmtDate(o.dvf.date)}${o.dvf.prix?` · ${fmtEur(o.dvf.prix)}`:""}${o.dvf.surface?` · ${fmtNum(o.dvf.surface)} m² vendus`:""}${o.dvf.approx?' <span class="hint">(adresse rapprochée)</span>':""}</dd>`:""}</dl>
      ${owners}
      ${lq?`<div class="box"><span class="t">${lq.liquidation?"Ancien occupant liquidé":"Ancien occupant en procédure"}</span>${lq.mandataire?`<span>Mandataire : <b>${esc(lq.mandataire)}</b></span><span class="hint">Il a le bail dans son dossier et connaît donc le bailleur.</span>`:`<span>Mandataire non trouvé dans l'annonce.</span>`}<div class="links">${lk(safeUrl(lq.annonce_mandataire||lq.derniere_url),"Annonce BODACC")}</div></div>`:""}
      <div class="links">${lk(sv,"Street View")}${lk(gp,"Géoportail")}${lk(d.siret?L_.siret(d.siret):"","Ancien occupant")}${lk(L_.pappersImmo(),"Pappers Immobilier")}</div>
      <div class="links"><button class="btn sm primary" type="button" data-copy>Copier la fiche</button>${lk(REPERAGES_URL,"Ouvrir les repérages")}</div>
    </div>`;
  } else if (kind==="proc"){
    h=`<div class="d-head"><div><h2>${esc(o.nom||o.exploitant)}</h2><div class="sub">${esc(addr)}</div></div><button class="btn sm x" type="button" data-close>Fermer</button></div>
    <div class="d-body"><div><span class="pill ${procCls(o.procedure)}">${esc(o.famille||"Procédure")}</span></div>
      <dl class="kv"><dt>Jugement</dt><dd>${esc(o.procedure||"")}</dd><dt>Date</dt><dd>${fmtDate(o.date_jugement)}</dd><dt>Exploitant</dt><dd>${esc(o.exploitant||"")}</dd><dt>Activité</dt><dd>${esc(nafLabel(o.naf))}</dd>${surfText(o)?`<dt>Surface du local</dt><dd>${esc(surfText(o))}</dd>`:""}${o.mandataire?`<dt>Mandataire</dt><dd>${esc(o.mandataire)}</dd>`:""}${o.tribunal?`<dt>Tribunal</dt><dd>${esc(o.tribunal)}</dd>`:""}</dl>
      <p class="hint" style="margin:0">Commerce encore ouvert : le local peut se libérer si l'activité s'arrête.</p>
      <div class="links">${lk(safeUrl(o.url),"Annonce BODACC")}${lk(sv,"Street View")}${lk(gp,"Géoportail")}${lk(L_.siret(o.siret),"Établissement")}</div>
      <div class="links"><button class="btn sm primary" type="button" data-copy>Copier la fiche</button>${lk(REPERAGES_URL,"Ouvrir les repérages")}</div></div>`;
  } else {
    h=`<div class="d-head"><div><h2>${esc(titleCase(o.adresse)||"Permis "+o.numero)}</h2><div class="sub">${esc(o.cp)} ${esc(titleCase(o.commune))}</div></div><button class="btn sm x" type="button" data-close>Fermer</button></div>
    <div class="d-body"><div><span class="pill ${o.non_sorti?"warn":/achev/i.test(o.etat)?"ok":/annul/i.test(o.etat)?"crit":"mid"}">${esc(o.non_sorti?"Non sorti":o.etat)}</span></div>
      <dl class="kv"><dt>Type</dt><dd>${esc(o.type)} ${esc(o.numero)}</dd><dt>Autorisé le</dt><dd>${fmtDate(o.date_autorisation)}</dd>${o.date_chantier?`<dt>Chantier ouvert</dt><dd>${fmtDate(o.date_chantier)}</dd>`:""}<dt>Demandeur</dt><dd>${esc(o.demandeur||"")}</dd><dt>Commerce créé</dt><dd>${fmtNum(o.surf_commerce)} m²</dd>${o.surf_commerce_demolie?`<dt>Commerce démoli</dt><dd>${fmtNum(o.surf_commerce_demolie)} m²</dd>`:""}${o.parcelle?`<dt>Parcelle</dt><dd>${esc(o.parcelle)}</dd>`:""}</dl>
      ${o.non_sorti?`<p class="hint" style="margin:0">Autorisé depuis plus de deux ans sans ouverture de chantier déclarée. Beaucoup de chantiers ne sont jamais déclarés : vérifiez sur place.</p>`:""}
      <div class="links">${lk(sv,"Street View")}${lk(gp,"Géoportail")}${lk(o.siren_demandeur?L_.siren(o.siren_demandeur):"","Demandeur")}</div></div>`;
  }
  el.innerHTML=h; el.hidden=false; document.body.classList.add("detail-open");
  el.querySelector("[data-close]").addEventListener("click", closeDetail);
  const cb=el.querySelector("[data-copy]"); if(cb) cb.addEventListener("click", ()=>copyText(kind==="vac"?vacFiche(o):`${o.nom||o.exploitant}\n${addr}\n${o.procedure||""} (${fmtDate(o.date_jugement)})${o.mandataire?"\nMandataire : "+o.mandataire:""}`));
  showParcel(o);
}
function closeDetail(){ $("#detail").hidden=true; document.body.classList.remove("detail-open"); selected=null; if(parcelLayer){ map.removeLayer(parcelLayer); parcelLayer=null; } }
document.addEventListener("keydown", e=>{ if(e.key==="Escape" && !$("#detail").hidden) closeDetail(); });
async function showParcel(o){
  if (parcelLayer){ map.removeLayer(parcelLayer); parcelLayer=null; }
  if (!o.lat || !o.lon) return;
  try{
    const geom=JSON.stringify({type:"Point",coordinates:[o.lon,o.lat]});
    const r=await fetch(`https://apicarto.ign.fr/api/cadastre/parcelle?geom=${enc(geom)}&_limit=1`);
    if(!r.ok || selected!==o) return;
    const j=await r.json(); if(!j.features||!j.features.length || selected!==o) return;
    parcelLayer=L.geoJSON(j.features[0],{style:{color:"#F2C230",weight:3,fillOpacity:.12,fillColor:"#F2C230"},interactive:false}).addTo(map);
  }catch(e){}
}

/* ---------- Filtres ---------- */
const FIELDS = {q:"#f-q",commune:"#f-commune",ptype:"#f-ptype",age:"#f-age",smin:"#f-smin",smax:"#f-smax",ferme:"#f-ferme",prio:"#f-prio",act:"#f-act",proc:"#f-proc",permis:"#f-permis"};
function syncInputs(){ Object.entries(FIELDS).forEach(([k,s])=>{ $(s).value=F[k]??""; }); }
let fT=null;
Object.entries(FIELDS).forEach(([k,s])=>$(s).addEventListener("input", e=>{
  F[k]=e.target.value; store.set("atlas-filtres", JSON.stringify(F));
  clearTimeout(fT); fT=setTimeout(()=>{ rebuild(); if(k==="commune" && F.commune) fitCommune(); }, e.target.type==="search"||e.target.type==="number"?250:0);
}));
$("#f-reset").addEventListener("click", ()=>{ Object.keys(F).forEach(k=>F[k]= k==="age"?"0":""); syncInputs(); store.set("atlas-filtres", JSON.stringify(F)); rebuild(); });
const depProcs = () => D.proc.filter(o=>!o.dep || o.dep===D.dep);
function fitCommune(){
  const pts=[...D.vac,...depProcs(),...D.permis].filter(o=>o.lat&&o.lon&&titleCase(o.commune)===F.commune).map(o=>[o.lat,o.lon]);
  if (pts.length) map.fitBounds(L.latLngBounds(pts).pad(0.1), {maxZoom:16});
}
[["#L-vac","vac"],["#L-proc","proc"],["#L-permis","permis"]].forEach(([s,k])=>{
  const saved=store.get("atlas-couche-"+k); if(saved!==null) $(s).checked = saved==="1";
  $(s).addEventListener("change", e=>{ store.set("atlas-couche-"+k, e.target.checked?"1":"0"); e.target.checked?G[k].addTo(map):map.removeLayer(G[k]); renderList(); });
});
$("#sheetToggle").addEventListener("click", ()=>{ const p=$("#panel"); const c=p.classList.toggle("collapsed"); $("#sheetToggle").textContent=c?"Filtres et liste":"Réduire"; $("#sheetToggle").setAttribute("aria-expanded", String(!c)); });

/* ---------- Déchiffrement ---------- */
const b64 = s => Uint8Array.from(atob(s), c=>c.charCodeAt(0));
let PW = "", KEY = null, KEY_SALT = "";
async function openFile(url, pw){
  const r = await fetch(url, {cache:"no-store"});
  if (!r.ok) throw new Error("fichier");
  const e = await r.json();
  if (!KEY || KEY_SALT !== e.salt || PW !== pw){
    const km = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"]);
    KEY = await crypto.subtle.deriveKey({name:"PBKDF2", salt:b64(e.salt), iterations:e.iter, hash:"SHA-256"}, km, {name:"AES-GCM", length:256}, false, ["decrypt"]);
    KEY_SALT = e.salt; PW = pw;
  }
  let plain;
  try { plain = await crypto.subtle.decrypt({name:"AES-GCM", iv:b64(e.iv)}, KEY, b64(e.ct)); }
  catch(_) { KEY = null; throw new Error("mdp"); }
  const txt = await new Response(new Blob([plain]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  return JSON.parse(txt);
}
const decrypt = pw => openFile("donnees.json", pw);

function fillCommunes(){
  const sel=$("#f-commune"); sel.querySelectorAll("option:not(:first-child)").forEach(o=>o.remove());
  const communes=[...new Set([...D.vac,...depProcs(),...D.permis].map(o=>titleCase(o.commune)).filter(Boolean))].sort((a,b)=>a.localeCompare(b,"fr"));
  sel.insertAdjacentHTML("beforeend", communes.map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join(""));
  if (F.commune && !communes.includes(F.commune)){ F.commune=""; store.set("atlas-filtres", JSON.stringify(F)); }
  sel.value = F.commune;
}
function fitDep(){
  const pts=[...D.vac,...D.permis,...depProcs()].filter(o=>o.lat&&o.lon).map(o=>[o.lat,o.lon]);
  if (pts.length) map.fitBounds(L.latLngBounds(pts).pad(0.02), {maxZoom:13});
}
let depSeq = 0;
async function loadDep(code, fit){
  const seq = ++depSeq; const info = D.deps.find(x=>x.code===code);
  $("#dep-info").textContent = "Chargement…";
  try{
    const data = await openFile(`d/${enc(code)}.json`, PW);
    if (seq !== depSeq) return;
    D.dep = code; D.vac = data.vacants||[]; D.permis = data.permis||[];
    store.set("atlas-dep", code);
    $("#dep-info").textContent = info ? `${fmtNum(info.vacants)} vacants probables · calculé le ${fmtDate(info.genere)}` : "";
    fillCommunes(); closeDetail(); rebuild();
    if (F.commune) fitCommune(); else if (fit) fitDep();
  }catch(e){
    if (seq === depSeq) $("#dep-info").textContent = "Impossible d'ouvrir ce département. Rechargez la page.";
  }
}
function start(index){
  D.genere = index.genere||"";
  if (index.departements){
    D.deps = index.departements.slice().sort((a,b)=>a.code.localeCompare(b.code));
    D.proc = index.procedures||[];
  } else {   // ancien format : un seul département
    D.deps = []; D.dep = "13"; D.vac = index.vacants||[]; D.proc = index.procedures||[]; D.permis = index.permis||[];
  }
  const sel = $("#f-dep");
  sel.innerHTML = D.deps.map(x=>`<option value="${esc(x.code)}">${esc(x.code)} – ${esc(x.nom)}</option>`).join("");
  sel.disabled = D.deps.length < 2;
  sel.addEventListener("change", e=>{ F.commune=""; store.set("atlas-filtres", JSON.stringify(F)); loadDep(e.target.value, true); });
  $("#f-ptype").insertAdjacentHTML("beforeend", PTYPES.map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join(""));
  syncInputs();
  const hint=document.querySelector("#f-reset + .hint");
  if (hint) hint.textContent = "Les filtres s'appliquent à toutes les couches : un point sans l'information filtrée est masqué. Vacants et permis : département choisi ; commerces en procédure : toute la France. Surface : celle du local, d'après les DPE tertiaires de l'ADEME, sinon la surface vendue à la même adresse ; pour les permis, la surface de commerce autorisée.";
  $("#meta").innerHTML = D.genere ? `Données du<br>${fmtDate(D.genere)}` : "";
  $("#login").hidden=true; $("#panel").hidden=false;
  if (window.innerWidth<760){ $("#panel").classList.add("collapsed"); $("#sheetToggle").textContent="Filtres et liste"; $("#sheetToggle").setAttribute("aria-expanded","false"); }
  ["vac","proc","permis"].forEach(k=>{ if($("#L-"+k).checked) G[k].addTo(map); });
  if (D.deps.length){
    const saved = store.get("atlas-dep");
    const code = D.deps.some(x=>x.code===saved) ? saved : D.deps.some(x=>x.code==="13") ? "13" : D.deps[0].code;
    sel.value = code;
    $("#dep-info").textContent = `${D.deps.length} département${D.deps.length>1?"s":""} sur 96 disponibles`;
    rebuild(); loadDep(code, true);
  } else {
    fillCommunes(); rebuild(); if (F.commune) fitCommune();
  }
}
$("#loginForm").addEventListener("submit", async e=>{
  e.preventDefault(); const pw=$("#pw").value; if(!pw) return;
  $("#loginBtn").disabled=true; $("#loginErr").textContent="Ouverture…";
  try{
    const data=await decrypt(pw); PW=pw;
    if ($("#remember").checked) store.set("atlas-mdp", pw); else store.del("atlas-mdp");
    $("#loginErr").textContent=""; start(data);
  }catch(err){
    $("#loginErr").textContent = err.message==="mdp" ? "Mot de passe incorrect." : "Les données ne sont pas encore disponibles. Réessayez plus tard.";
  }finally{ $("#loginBtn").disabled=false; }
});
(async()=>{
  const pw=store.get("atlas-mdp");
  if (pw){ try{ const data=await decrypt(pw); PW=pw; start(data); return; }catch(e){ store.del("atlas-mdp"); } }
  $("#pw").focus();
})();
})();
