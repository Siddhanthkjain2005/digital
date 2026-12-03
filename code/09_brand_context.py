"""Append national shipment benchmarks and purchase-category links to the household table."""
import csv
import gzip
import json
import os
import re
import tempfile
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed"
SOURCES = ROOT / "data/sources"
MARKETS = {"mobile":"smartphones", "computer":"pc_tablets", "audio":"tws"}

def columns():
    with (SOURCES / "india_brand_shipments_2023.csv").open() as f:
        records=list(csv.DictReader(f))
    sources=json.loads((SOURCES / "india_brand_sources.json").read_text())
    additions={}
    for r in records:
        cat, brand, period=r['hces_category'], r['brand'], r['quarter']
        metric='shipment_share_pct' if r['shipment_share_pct'] else 'named_brand_rank'
        slug=re.sub('[^a-z0-9]+','_',brand.lower())
        name=f"mkt_in_{MARKETS[cat]}_{slug}_{period.lower()}_{'pct' if metric=='shipment_share_pct' else 'rank'}"
        if name in additions: raise ValueError(f'Duplicate benchmark {name}')
        unit='percentage of national unit shipments' if metric=='shipment_share_pct' else 'rank by national unit shipments; percentage unavailable'
        desc=f"{brand}, {r['market']}, India, {period}: {unit}. National context repeated for every household. Deduplicate before aggregation."
        additions[name]=(r[metric],desc,sources[r['source_id']]['url'])
    for cat in MARKETS:
        additions['mkt_link_'+cat]=('',f"Market category key when Y_{cat}=1 in the 365-day survey window; blank otherwise. The key links the category to external comparisons. It does not identify the vendor.",'HCES Y_'+cat+' and india_brand_shipments_2023.csv')
    return additions

def main():
    additions=columns()
    dataset=PROCESSED/'hces2022_dde_household.csv.gz'
    book=PROCESSED/'codebook.csv'
    with ExitStack() as cleanup:
        def stage(suffix):
            with tempfile.NamedTemporaryFile(dir=PROCESSED,suffix=suffix,delete=False) as tmp:
                path=Path(tmp.name)
            cleanup.callback(path.unlink,missing_ok=True)
            return path
        target=stage('.csv.gz')
        dictionary=stage('.csv')
        constants=[data[0] for col,data in additions.items() if not col.startswith('mkt_link_')]
        count=0
        with gzip.open(dataset,'rt',newline='') as src,gzip.open(target,'wt',newline='',compresslevel=5) as out:
            rows=csv.reader(src); writer=csv.writer(out,lineterminator='\n')
            header=next(rows); kept=[i for i,k in enumerate(header) if k not in additions]
            if len(header)!=len(set(header)):raise ValueError('Household header has duplicate names')
            old=[header[i] for i in kept]; columns_new=[*old,*additions]
            idx={cat:header.index('Y_'+cat) for cat in MARKETS}
            writer.writerow(columns_new)
            for row in rows:
                if len(row)!=len(header):raise ValueError('Malformed household row')
                flags=[row[idx[cat]] for cat in MARKETS]
                if any(x not in ('0','0.0','1','1.0','') for x in flags):raise ValueError('Unexpected purchase flag')
                links=[cat if flag in ('1','1.0') else '' for cat,flag in zip(MARKETS,flags)]
                writer.writerow([*(row[i] for i in kept),*constants,*links]);count+=1
        with book.open(newline='') as f,dictionary.open('w',newline='') as out:
            entries=csv.DictReader(f);w=csv.DictWriter(out,fieldnames=entries.fieldnames,lineterminator='\n');w.writeheader()
            for entry in entries:
                if entry['variable'] not in additions:w.writerow(entry)
            for col,(_,desc,source) in additions.items():
                w.writerow({'variable':col,'description':desc,'source':source})
        if count==0:raise ValueError('Household dataset was empty')
        os.chmod(target,dataset.stat().st_mode & 0o777);os.chmod(dictionary,book.stat().st_mode & 0o777)
        os.replace(dictionary,book);os.replace(target,dataset)
    print(f'{count:,} household rows; {len(old)} original columns and {len(additions)} market columns.')

if __name__=='__main__':main()
