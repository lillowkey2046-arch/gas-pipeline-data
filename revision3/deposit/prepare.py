"""Prepare two local citation drafts. No publication, DOI registration or network requests."""
import argparse
import datetime
import json
from pathlib import Path
import re


def check(record):
    missing = []
    for name, kind in [('data', 'dataset'), ('software','software')]:
        r = record.get(name, {})
        for field in ('title','version','repository','doi','date','license_url'):
            if not isinstance(r.get(field), str) or not r[field].strip():
                missing.append(f'{name}.{field}')
        if r.get('doi') and not re.fullmatch(r'10\.\d{4,9}/\S+', r['doi']):
            missing.append(f'{name}.doi format')
        if r.get('license_url') and not re.fullmatch(r'https?://\S+', r['license_url']):
            missing.append(f'{name}.license_url format')
        if r.get('date'):
            try:
                datetime.date.fromisoformat(r['date'])
            except ValueError:
                missing.append(f'{name}.date format')
        if not isinstance(r.get('authors'),list) or not r['authors']:
            missing.append(f'{name}.authors')
        else:
            for i,a in enumerate(r['authors']):
                if (not isinstance(a,dict) or set(a) not in [{'name'}, {'given-names','family-names'}]
                        or any(not isinstance(v,str) or not v.strip() for v in a.values())):
                    missing.append(f'{name}.authors[{i}]')
    if record.get('data',{}).get('doi') and record['data']['doi']==record.get('software',{}).get('doi'):
        missing.append('supply distinct identifiers for the two-record workflow')
    return missing


def draft(r, kind):
    q=lambda value:json.dumps(value,ensure_ascii=False)
    lines=['cff-version: 1.2.0',f'type: {kind}', 'message: "Please cite this archived version."',
           'title: '+q(r['title']), 'authors:']
    names=[]
    for a in r['authors']:
        fields=list(a.items())
        for i,(k,v) in enumerate(fields):
            lines.append(('  - ' if i==0 else '    ')+k+': '+q(v))
        names.append(a['name'] if 'name' in a else a['family-names']+', '+a['given-names'])
    url = 'https://doi.org/'+r['doi']
    lines.extend([k+': '+q(r[f]) for k,f in [('version','version'),('doi','doi'),('license-url','license_url')]])
    lines+=['date-released: '+q(r['date']), 'url: '+q(url)]
    cite = '{} ({}). {}. {}. {}. {}'.format(' & '.join(names),r['date'][:4],r['title'],r['version'],r['repository'],url)
    return '\n'.join(lines)+'\n',cite+'\n'


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('metadata',type=Path)
    cli.add_argument('--output',type=Path)
    args=cli.parse_args()
    record=json.loads(args.metadata.read_text(encoding='utf-8'))
    keys=check(record)
    if keys:
        print('Unconfirmed fields\n'+'\n'.join(keys))
        if args.output: raise SystemExit(2)
    elif args.output:
        args.output.mkdir(exist_ok=False,parents=True)
        for key,kind in [('data','dataset'),('software','software')]:
            a,b=draft(record[key],kind)
            folder=args.output/key
            folder.mkdir()
            (folder/'CITATION.cff').write_text(a,encoding='utf-8')
            (folder/'citation.txt').write_text(b,encoding='utf-8')
    else:
        print('Fields populated. Check the entries against the approved records.')

