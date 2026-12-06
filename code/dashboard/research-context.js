/* Dashboard views for the published shipment series and the HCES spending-gap table. */
(() => {
  'use strict';
  const data = window.DASHBOARD_DATA;
  const series = data.brandMarket.observations;
  const sources = data.brandMarket.sources;
  function node(tag, text, cls) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  }
  function projectURL(key, params = {}) {
    const url = new URL(document.querySelector('.project-links [data-page="' + key + '"]').href);
    Object.entries(params).forEach(([k,v]) => url.searchParams.set(k,v));
    return url.href;
  }
  function link(label, href) {
    const anchor = node('a', label); anchor.href = href;
    return anchor;
  }
  function select(label, items, value) {
    const wrapper = node('label',label), control = node('select');
    for (const [key,title] of items) control.add(new Option(title,key));
    control.value = value;wrapper.append(control);
    return {wrapper,control};
  }
  function vendorCard(panel) {
    const card=node('section',undefined,'context-card');
    const title=node('h3','National brand shipments');
    const category=select('Tracked market',[...new Map(series.map(r=>[r.hces_category,r.market]))],'mobile');
    const quarters=[...new Set(series.map(r=>r.quarter))].sort();
    const quarter=select('Shipment quarter',quarters.map(q=>[q,q.slice(-2)+' '+q.slice(0,4)]),quarters.at(-1));
    const controls=node('div',undefined,'context-controls');controls.append(category.wrapper,quarter.wrapper);
    const tbody=node('tbody'),table=node('table'),thead=table.createTHead(),head=thead.insertRow();
    for(const heading of ['Vendor','Share of units shipped','Named rank']) {
      const th=node('th',heading);th.scope='col';head.append(th);
    }
    table.append(tbody);
    const source=node('p',undefined,'context-source');
    const note=node('p','The tracker measures units shipped across India. HCES measures household purchases by device category. State and household-segment filters apply to the survey figures only.','digital-note');
    const prices=link('Compare retail prices and household purchase rates', projectURL('prices'));
    card.append(title,note,controls,table,source,prices);
    panel.append(card);
    let population='All India';
    function render() {
      prices.href=projectURL('prices',{market:category.control.value});
      const rows=series.filter(r=>r.hces_category===category.control.value && r.quarter===quarter.control.value);
      tbody.replaceChildren();
      for(const r of rows) {
        const tr=node('tr'),brand=node('th'),share=node('td'),rank=node('td',r.named_brand_rank||'—');
        brand.scope='row';
        if(r.brand==='Others') brand.textContent=r.brand;
        else brand.append(link(r.brand,projectURL('brands',{market:r.hces_category,quarter:r.quarter,brand:r.brand,group:population})));
        if(r.shipment_share_pct==='') share.textContent='Share unavailable';
        else {
          const line=node('div',undefined,'context-share'),rail=node('span',undefined,'context-rail'),fill=node('i'),value=node('span',r.shipment_share_pct+'%');
          fill.style.width=r.shipment_share_pct+'%';rail.setAttribute('aria-hidden','true');rail.append(fill);line.append(rail,value);share.append(line);
        }
        tr.append(brand,share,rank);tbody.append(tr);
      }
      source.replaceChildren();
      for(const id of new Set(rows.map(r=>r.source_id))) {
        const s=sources[id];source.append(link(s.publisher+' · '+s.title,s.url),node('span',s.locator));
      }
    }
    category.control.addEventListener('change',render);quarter.control.addEventListener('change',render);render();
    return group=>{if(group!==population){population=group;render();}};
  }
  function gapCard(panel) {
    const card=node('section',undefined,'context-card');
    const pair=select('Compare households',[['sector','Urban and rural'],['quintiles','Highest and lowest spending fifths']],'sector');
    const category=select('Device category',[['basket','All three categories'],['mobile','Mobile handsets'],['computer','Computers and related goods'],['audio','Audio and Bluetooth devices']],'basket');
    const controls=node('div',undefined,'context-controls');controls.append(pair.wrapper,category.wrapper);
    const readout=node('div',undefined,'context-readout'), source=link('Explore estimates and confidence intervals',projectURL('gaps'));
    card.append(node('h3','What explains the spending gap?'),controls,readout,source);panel.append(card);
    const money=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0});
    function render(){
      const r=data.tables.T15_spending_gap.find(x=>x.pair===pair.control.value && x.category===category.control.value);
      source.href=projectURL('gaps',{pair:r.pair,category:r.category});
      if(r.sparse){readout.textContent='Too few sampled buyers to report this comparison.';return;}
      const headline=node('p');headline.append(node('strong',money.format(r.gap)),' more per household in '+r.group1.toLowerCase()+' than in '+r.group0.toLowerCase()+' households over 365 days.');
      readout.replaceChildren(headline,node('p',money.format(r.participation)+' comes from differences in how many households buy. '+money.format(r.outlay)+' comes from differences in spending among buyers. Components are rounded independently.'));
    }
    pair.control.addEventListener('change',render);category.control.addEventListener('change',render);render();
  }
  function productComparison(card,category,group) {
    const records=series.filter(r=>r.hces_category===category && r.named_brand_rank==='1');
    const r=records.sort((a,b)=>b.quarter.localeCompare(a.quarter))[0];
    if(!r)return;
    const line=node('p',undefined,'context-source');
    line.append(link(r.brand+' · '+(r.shipment_share_pct ? r.shipment_share_pct+'% of national shipments' : 'ranked first in shipments'),projectURL('brands',{market:category,quarter:r.quarter,brand:r.brand,group})),node('span',r.market+' · '+r.quarter.slice(-2)+' '+r.quarter.slice(0,4)+' · '+sources[r.source_id].publisher));
    card.append(line);
  }
  function about(container) {
    const chunks=[...new Set(series.map(r=>r.market))];
    container.append(node('h3','Brand trackers and household evidence'),node('p',series.length+' national market observations cover '+chunks.join(', ')+' in Q1 and Q2 2023. Shipment shares and ranks come from external publications. The household file links purchases through the HCES category code. It contains no household-level brand or retailer field.'));
    const references=node('ul');
    for(const s of Object.values(sources)){const li=node('li');li.append(link(s.title+' · '+s.publisher,s.url));references.append(li);}
    container.append(references,link('Explore the brand evidence graph',projectURL('brands')));
  }
  window.deviceEvidence={vendorCard,gapCard,productComparison,about};
})();
