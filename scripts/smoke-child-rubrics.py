"""Built public Vue + native GET/SSR markup fixture; real PostgreSQL projections
are tested in logos-backend's independent hosted HTTPS contract suite."""
import argparse
from html import escape
import importlib.util
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)
API=smoke.API
ROOT='/catalog/theology'
CHILD='/catalog/church-history'
LEAF='/catalog/ancient-church'
ROUTES={ROOT:'theology',CHILD:'church-history',LEAF:'ancient-church'}

def rubric(number,slug,title,parent=None):
    return {**smoke.CATEGORY,'id':f'00000000-0000-4000-8000-{number:012d}','slug':slug,'title':title,'parent_id':parent,'description':''}
THEOLOGY=rubric(100,'theology','Богословие')
HISTORY=rubric(101,'church-history','Общецерковная история',THEOLOGY['id'])
ANCIENT=rubric(102,'ancient-church','История Древней Церкви',HISTORY['id'])
DOGMA=rubric(103,'dogma','Догматическое богословие',THEOLOGY['id'])
CATEGORIES=[THEOLOGY,HISTORY,ANCIENT,DOGMA]
BY_SLUG={r['slug']:r for r in CATEGORIES}
ARTICLES=[{**smoke.CARD,'id':'00000000-0000-4000-8000-000000000201','slug':'history-fixture','title':'Материал истории','category':HISTORY},
          {**smoke.CARD,'id':'00000000-0000-4000-8000-000000000202','slug':'ancient-fixture','title':'Материал древности','category':ANCIENT}]
def children(slug):
    return [r for r in CATEGORIES if r['parent_id']==BY_SLUG[slug]['id']]
def direct(slug,query):
    rows=[a for a in ARTICLES if not slug or a['category']['slug']==slug]
    q=query.get('q',[''])[0].casefold()
    start=query.get('from',[''])[0];end=query.get('to',[''])[0]
    return [r for r in rows if q in r['title'].casefold() and (not start or start<=r['published_at'][:10]) and (not end or end>=r['published_at'][:10])]

def fixture_handler(dist,origin):
    base=smoke.make_handler(dist,origin,[],editor_entry='/fixture-editor')
    html=(dist/'index.html').read_text(encoding='utf-8')
    class Handler(base):
        def do_GET(self):
            url=urlsplit(self.path);path=url.path;query=parse_qs(url.query)
            payload=None
            if path==API+'/categories':payload={'site':smoke.SITE,'items':CATEGORIES}
            elif path.startswith(API+'/categories/') and path.rsplit('/',1)[1] in BY_SLUG:
                slug=path.rsplit('/',1)[1];payload={'site':smoke.SITE,'item':BY_SLUG[slug],'children':children(slug)}
            elif path==API+'/publications':
                rows=direct(query.get('category',[''])[0],query);payload={'site':smoke.SITE,'items':rows,'pagination':{'total':len(rows),'limit':24,'offset':0}}
            elif path==API+'/settings':
                payload={'settings':{'site_name':'Логос','menu':[{'label':'Богословие','path':ROOT}],'home_latest_limit':6,'featured_materials':[]}}
            elif path==API+'/bootstrap':
                payload={'site':{**smoke.SITE,'base_url':origin},'contract':smoke.CONTRACT,'categories':CATEGORIES,'latest_publications':ARTICLES,'collections':[]}
            elif path.startswith(API+'/publications/'):
                row=next((r for r in ARTICLES if path.endswith('/'+r['slug'])),None)
                if row:payload={'site':smoke.SITE,'item':{**row,'content':'<p>Публичный текст стенда.</p>'}}
            if payload is not None:
                data=json.dumps(payload,ensure_ascii=False).encode()
                self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('X-JSInt-Public-API',smoke.CONTRACT);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            if path not in ROUTES:return super().do_GET()
            slug=ROUTES[path];cat=BY_SLUG[slug];childs=children(slug);rows=direct(slug,query)
            body='<main class="container"><h1>'+escape(cat['title'])+'</h1>'
            if childs:
                body+='<section class="rubric-children" aria-labelledby="rubric-children-title"><h2 id="rubric-children-title">Подрубрики</h2><ul class="rubric-children__list">'+''.join(
                    '<li><a class="rubric-folder" href="/catalog/'+r['slug']+'"><span class="rubric-folder__mark" aria-hidden="true"></span><span class="rubric-folder__title">'+escape(r['title'])+'</span><span class="rubric-folder__arrow" aria-hidden="true">→</span></a></li>' for r in childs)+'</ul></section>'
            q=query.get('q',[''])[0];start=query.get('from',[''])[0];end=query.get('to',[''])[0];active=bool(q or start or end)
            if rows or active:
                def field(name,value,kind='hidden',bound=None):
                    limit=(' '+bound[0]+'="'+escape(bound[1],quote=True)+'"') if bound and bound[1] else ''
                    return '<input type="'+kind+'" name="'+name+'" value="'+escape(value,quote=True)+'"'+limit+'>'
                def hidden(name,value):return field(name,value) if value else ''
                reset=path+('?' + urlencode({'q':q}) if q else '')
                body+='<h2>Материалы рубрики</h2><div class="publication-list__filters"><form method="get" action="'+path+'" class="publication-filter-search">'+hidden('from',start)+hidden('to',end)+'<div class="search-field"><span aria-hidden="true">⌕</span><input type="search" name="q" value="'+escape(q,quote=True)+'" placeholder="Поиск по материалам..." aria-label="Поиск по материалам"></div><button type="submit" class="button button--outline">Найти</button></form><details class="publication-period"'+(' open' if start or end else '')+'><summary>Период</summary><form method="get" action="'+path+'" class="publication-period__fields">'+hidden('q',q)+'<label>С '+field('from',start,'date',('max',end))+'</label><label>По '+field('to',end,'date',('min',start))+'</label><button type="submit" class="button button--outline">Применить даты</button>'+('<a class="text-link" href="'+reset+'">Сбросить даты</a>' if start or end else '')+'</form></details></div>'
            if rows:body+='<ul class="publication-list__items">'+''.join('<li><h2><a href="'+path+'/'+r['slug']+'">'+r['title']+'</a></h2></li>' for r in rows)+'</ul>'
            elif active:body+='<p>Материалы не найдены.</p>'
            elif not childs:body+='<p>Опубликованных материалов пока нет.</p>'
            body+='</main>'
            doc=html.replace('</head>',f'<meta name="logos-editor-entry-path" content=""><link rel="canonical" href="{origin+path}"></head>',1)
            doc=re.sub(r'<noscript>.*?</noscript>','',doc,flags=re.S)
            doc=doc.replace('<div id="app"></div>','<div id="app"><div class="site-shell public-prerender"><header class="site-header"><nav class="site-header__nav"><a href="'+ROOT+'">Богословие</a></nav></header>'+body+'</div></div>')
            data=doc.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    return Handler

def check(browser,origin,width,js,shots):
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True,java_script_enabled=js,reduced_motion='reduce')
    outside=[];errors=[]
    def guard(route):
        if route.request.url.startswith(origin+'/'):route.continue_()
        else:outside.append(route.request.url);route.abort()
    ctx.route('**/*',guard);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    mode='mounted' if js else 'nojs'
    def ready(heading):
        expect(page.get_by_role('heading',name=heading,exact=True)).to_be_visible(timeout=15000)
        if js:expect(page.locator('.public-prerender')).to_have_count(0)
        else:expect(page.locator('.public-prerender')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    def photo(name):
        if shots:
            shots.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(shots/f'{name}-{mode}-{width}.png'),full_page=True)
    try:
        page.goto(origin+ROOT);ready('Богословие')
        folders=page.get_by_role('region',name='Подрубрики')
        expect(folders.get_by_role('link')).to_have_count(2)
        expect(folders.get_by_role('link',name='Общецерковная история')).to_have_attribute('href',CHILD)
        expect(page.get_by_text('В рубрике пока нет материалов')).to_have_count(0)
        expect(page.get_by_text('Опубликованных материалов пока нет.')).to_have_count(0)
        expect(page.locator('.publication-list__filters')).to_have_count(0)
        photo('parent')
        folders.get_by_role('link',name='Общецерковная история').click()
        ready('Общецерковная история')
        expect(page.get_by_role('region',name='Подрубрики').get_by_role('link')).to_have_count(1)
        expect(page.locator('a[href="'+CHILD+'/history-fixture"]')).to_have_attribute('href',CHILD+'/history-fixture')
        expect(page.locator('a[href="'+LEAF+'/ancient-fixture"]')).to_have_count(0)
        expect(page.locator('.publication-period')).not_to_have_attribute('open','')
        search=page.get_by_role('searchbox',name='Поиск по материалам');expect(search).to_be_visible()
        page.locator('.publication-period summary').click();dates=page.locator('.publication-period__fields')
        expect(dates).to_be_visible()
        assert dates.evaluate('''el=>{const [a,b]=el.querySelectorAll('input[type=date]'),x=a.getBoundingClientRect(),y=b.getBoundingClientRect();return x.height>=40 && y.height>=40 && x.width>=110 && y.width>=110 && Math.abs(y.left-x.left)<=190 && Math.abs(y.top-x.top)<=80 && el.scrollWidth<=el.clientWidth+1}''')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        photo('period')
        search.fill('Материал')
        if not js:page.get_by_role('button',name='Найти',exact=True).click()
        page.wait_for_url('**/*q=*');ready('Общецерковная история')
        if not page.locator('.publication-period').get_attribute('open')=='':
            page.locator('.publication-period summary').click()
        page.locator('.publication-period__fields input[type=date]').nth(0).fill('2027-01-01')
        page.locator('.publication-period__fields input[type=date]').nth(1).fill('2027-01-02')
        page.get_by_role('button',name='Применить даты').click()
        page.wait_for_url('**/*from=2027-01-01*');ready('Общецерковная история')
        expect(page.get_by_text('Материалы не найдены',exact=False)).to_be_visible()
        expect(page.get_by_role('link',name='История Древней Церкви')).to_have_attribute('href',LEAF)
        assert parse_qs(urlsplit(page.url).query).get('q')==['Материал']
        expect(page.locator('.publication-period__fields input[type=date]').nth(0)).to_have_value('2027-01-01')
        page.get_by_role('link',name='История Древней Церкви').click();ready('История Древней Церкви')
        expect(page.locator('a[href="'+LEAF+'/ancient-fixture"]')).to_have_attribute('href',LEAF+'/ancient-fixture')
        page.go_back();ready('Общецерковная история')
        expect(page.locator('.publication-period__fields input[type=date]').nth(1)).to_have_value('2027-01-02')
        page.get_by_text('Сбросить даты',exact=True).click();page.wait_for_url(lambda u:'from=' not in u)
        expect(page.locator('a[href="'+CHILD+'/history-fixture"]')).to_be_visible()
        assert parse_qs(urlsplit(page.url).query).get('q')==['Материал']
        assert not outside and not errors,(outside,errors)
        print(f'PASS child rubrics {width}/{mode}: direct folder/article links, compact dates, filter query/back/reset, no overflow')
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);parser.add_argument('--chromium-executable')
    args=parser.parse_args();origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-child-rubrics-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),fixture_handler(args.dist.resolve(strict=True),origin)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(**({'executable_path':args.chromium_executable} if args.chromium_executable else {}))
                    try:
                        for width in (360,390,1280):
                            for js in (False,True):check(browser,origin,width,js,args.screenshots)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
