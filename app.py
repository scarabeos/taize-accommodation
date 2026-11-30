    #!/usr/bin/env python3
# Lokalna baza kontaktow: Python + SQLite, bez zewnetrznych bibliotek.
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import sqlite3, json, csv, io, webbrowser, threading, shutil, datetime

HERE = Path(__file__).resolve().parent
DB = HERE / "kontakty.db"
BACKUP_DIR = HERE / "backups"
HOST, PORT = "127.0.0.1", 8765

FIELDS = ["full_name","gender","address","postal_code","city","phone","email",
          "accept_min","accept_max","lunch_dec_26","lunch_jan_1","notes"]
GENDER_OPTIONS = ("Mężczyźni", "Kobiety", "Nie zaznaczono")
# Single free-text field capturing notes from the follow-up phone call with each host.
CALL_FIELD = "call_notes"

HTML = r"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Taize baza kontaktów</title>
<style>
:root{font-family:system-ui,Segoe UI,Arial,sans-serif;color:#202938;background:#f3f5f8}
*{box-sizing:border-box}body{margin:0;overflow-x:hidden}.wrap{width:98%;max-width:none;margin:24px auto;padding:0 16px}
header{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:22px}
h1{font-size:27px;margin:0}.sub{color:#667085;margin-top:5px}
.panel{background:white;border:1px solid #e3e7ee;border-radius:14px;padding:20px;margin-bottom:18px;box-shadow:0 3px 14px #172b4d0a}
h2{font-size:18px;margin:0 0 16px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
label{display:block;font-size:13px;font-weight:650;margin-bottom:6px;color:#344054}
input,textarea{width:100%;border:1px solid #cfd5df;border-radius:8px;padding:10px 11px;font:inherit;background:white}
input[type=checkbox]{width:auto;margin:2px 0;accent-color:#2457d6}
textarea{min-height:72px;resize:vertical}.full{grid-column:1/-1}
.actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:15px}
button,.button{border:0;border-radius:8px;padding:10px 14px;font:inherit;font-weight:650;cursor:pointer;text-decoration:none;display:inline-block}
.primary{background:#2457d6;color:white}.secondary{background:#edf1f7;color:#263244}.danger{background:#fff0f0;color:#b42318}.small{padding:6px 9px;font-size:13px}
.stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px;margin-bottom:18px}
.stat{background:white;border:1px solid #e3e7ee;border-radius:14px;padding:16px 20px;box-shadow:0 3px 14px #172b4d0a}
.stat-label{color:#667085;font-size:13px}.stat-value{display:block;color:#202938;font-size:25px;font-weight:700;margin-top:3px}
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:14px}.toolbar input{max-width:390px}.toolbar select{width:auto;min-width:160px;max-width:100%;border:1px solid #cfd5df;border-radius:8px;padding:10px 11px;font:inherit;background:white}
.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:1050px}th,td{text-align:left;padding:11px 7px;border-bottom:1px solid #edf0f4;font-size:13px;vertical-align:top}th{color:#667085;font-size:11px;text-transform:uppercase;letter-spacing:.03em}
tr.checked{background:#f0f9f4}
.muted{color:#667085}.empty{text-align:center;padding:28px;color:#667085}.notice{font-size:12px;color:#667085;margin-top:12px;line-height:1.5}
#status{margin-left:4px;color:#167647;font-size:13px}
.modal-overlay{position:fixed;inset:0;background:#202938b3;display:flex;align-items:center;justify-content:center;padding:20px;z-index:20}
.modal-overlay[hidden]{display:none}
.linklike{background:none;border:0;padding:0;color:#2457d6;font:inherit;font-weight:650;cursor:pointer;text-decoration:underline}
.modal{max-width:640px;width:100%;max-height:85vh;overflow:auto}
.modal-wide{max-width:760px}
.field{margin-bottom:13px}
#checklistQuestions{padding-left:20px;color:#344054;font-size:13px;line-height:1.5}
@media(max-width:650px){.grid{grid-template-columns:1fr}.full{grid-column:auto}.wrap{width:90%;margin:20px auto;padding:0 12px}h1{font-size:23px}}
@media(max-width:650px){.stats{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:500px){.stats{grid-template-columns:1fr}}
</style></head><body><main class="wrap">
<header><div><h1>Taize baza kontaktów</h1><div class="sub">Dane zapisywane w pliku SQLite na tym komputerze</div></div>
<a class="button secondary" href="/backup">Pobierz kopię bazy</a></header>
<section class="stats" aria-label="Statystyki">
<div class="stat"><span class="stat-label">Liczba zapisanych osób / gospodarstw</span><strong class="stat-value" id="statPeople">0</strong></div>
<div class="stat"><span class="stat-label">Suma maksymalnej liczby przyjmowanych osób</span><strong class="stat-value" id="statAcceptMax">0</strong></div>
<div class="stat"><span class="stat-label">Liczba osób przyjmowanych przez gospodarstwa przyjmujące wolontariuszy 26.12</span><strong class="stat-value" id="statVolunteerPeople">0</strong></div>
</section>
<section class="panel"><h2 id="formTitle">Dodaj osobę / gospodarstwo</h2>
<form id="personForm"><input type="hidden" id="id">
<div class="grid">
<div class="full"><label for="full_name">Imię i nazwisko *</label><input id="full_name" required maxlength="200"></div>
<div class="full"><label for="address">Adres, ulica i numer</label><input id="address" maxlength="250"></div>
<div><label for="postal_code">Kod pocztowy</label><input id="postal_code" maxlength="20"></div>
<div><label for="city">Miasto</label><input id="city" maxlength="100"></div>
<div><label for="phone">Telefon</label><input id="phone" type="tel" maxlength="40"></div>
<div><label for="email">Adres e-mail</label><input id="email" type="email" maxlength="150"></div>
<div><label for="accept_min">Mogę przyjąć – minimum osób</label><input id="accept_min" type="number" min="0" step="1" placeholder="np. 1"></div>
<div><label for="accept_max">Mogę przyjąć – maksimum osób</label><input id="accept_max" type="number" min="0" step="1" placeholder="np. 4"></div>
<div><label for="lunch_dec_26">Mogę przyjąć wolontariuszy od 26 grudnia *</label><select id="lunch_dec_26" required><option value="" disabled selected>Wybierz odpowiedź</option><option value="Tak">Tak</option><option value="Nie">Nie</option></select></div>
<div><label for="lunch_jan_1">Mogę przyjąć na obiad 1 stycznia</label><input id="lunch_jan_1" type="number" min="0" step="1" placeholder="np. 0, 2 lub 3"></div>
<div><label for="gender">Płeć</label><select id="gender"><option value="Nie zaznaczono">Nie zaznaczono</option><option value="Mężczyźni">Mężczyźni</option><option value="Kobiety">Kobiety</option></select></div>
<div class="full"><label for="notes">Uwagi</label><textarea id="notes" maxlength="3000"></textarea></div>
</div><div class="actions"><button class="primary" type="submit">Zapisz</button><button class="secondary" type="button" id="cancel" hidden>Anuluj edycję</button><span id="status"></span></div>
<div class="notice">* Pole wymagane. Wprowadzaj wyłącznie dane, które masz prawo gromadzić.</div>
</form></section>
<section class="panel"><h2>Zapisane osoby</h2><div class="toolbar">
<input id="search" placeholder="Szukaj po nazwisku, telefonie, e-mailu lub mieście…">
<select id="filterGender" aria-label="Filtruj po płci"><option value="">Wszystkie płcie</option><option value="Mężczyźni">Mężczyźni</option><option value="Kobiety">Kobiety</option><option value="Nie zaznaczono">Nie zaznaczono</option></select>
<select id="filterVolunteers" aria-label="Filtruj po przyjmowaniu wolontariuszy"><option value="">Wolontariusze: wszystkie</option><option value="Tak">Wolontariusze: Tak</option><option value="Nie">Wolontariusze: Nie</option><option value="__empty">Wolontariusze: nie określono</option></select>
<a class="button secondary" href="/export.csv">Eksportuj CSV (Excel)</a><span class="muted" id="count"></span></div>
<div class="tablewrap"><table><thead><tr>
<th>Imię i nazwisko</th><th>Adres, ulica i numer</th><th>Kod</th><th>Miasto</th><th>Telefon</th><th>E-mail</th><th>Min.</th><th>Maks.</th><th>Wolontariusze 26.12</th><th>Obiad 1.01</th><th>Płeć</th><th>Uwagi</th><th>Sprawdzone</th><th>Kontakt</th><th>Akcje</th>
</tr></thead><tbody id="rows"></tbody></table></div><div class="empty" id="empty" hidden>Brak zapisanych osób.</div></section>
<div class="modal-overlay" id="checklistOverlay" hidden>
<div class="panel modal modal-wide"><h2>Kontakt telefoniczny – weryfikacja danych – <span id="checklistName"></span></h2>
<ol id="checklistQuestions" class="field"></ol>
<form id="checklistForm"><input type="hidden" id="checklistId">
<div class="grid">
<div class="full"><label for="ck_full_name">Imię i nazwisko *</label><input id="ck_full_name" required maxlength="200"></div>
<div class="full"><label for="ck_address">Adres, ulica i numer</label><input id="ck_address" maxlength="250"></div>
<div><label for="ck_postal_code">Kod pocztowy</label><input id="ck_postal_code" maxlength="20"></div>
<div><label for="ck_city">Miasto</label><input id="ck_city" maxlength="100"></div>
<div><label for="ck_phone">Telefon</label><input id="ck_phone" type="tel" maxlength="40"></div>
<div><label for="ck_email">Adres e-mail</label><input id="ck_email" type="email" maxlength="150"></div>
<div><label for="ck_accept_min">Mogę przyjąć – minimum osób</label><input id="ck_accept_min" type="number" min="0" step="1"></div>
<div><label for="ck_accept_max">Mogę przyjąć – maksimum osób</label><input id="ck_accept_max" type="number" min="0" step="1"></div>
<div><label for="ck_lunch_dec_26">Mogę przyjąć wolontariuszy od 26 grudnia *</label><select id="ck_lunch_dec_26" required><option value="" disabled>Wybierz odpowiedź</option><option value="Tak">Tak</option><option value="Nie">Nie</option></select></div>
<div><label for="ck_lunch_jan_1">Mogę przyjąć na obiad 1 stycznia</label><input id="ck_lunch_jan_1" type="number" min="0" step="1"></div>
<div><label for="ck_gender">Płeć</label><select id="ck_gender"><option value="Nie zaznaczono">Nie zaznaczono</option><option value="Mężczyźni">Mężczyźni</option><option value="Kobiety">Kobiety</option></select></div>
<div class="full"><label for="ck_notes">Uwagi</label><textarea id="ck_notes" maxlength="3000"></textarea></div>
</div>
<div class="field"><label for="call_notes">Notatki z rozmowy telefonicznej</label><textarea id="call_notes" style="min-height:140px"></textarea></div>
<div class="actions"><button class="primary" type="submit">Zapisz</button><button class="secondary" type="button" id="checklistCancel">Zamknij</button><span id="checklistStatus"></span></div>
</form></div></div>
</main>
<script>
const $=id=>document.getElementById(id);
const fields=['full_name','gender','address','postal_code','city','phone','email','accept_min','accept_max','lunch_dec_26','lunch_jan_1','notes'];
let people=[];
async function request(url,opts={}){const r=await fetch(url,opts);if(!r.ok){let e={};try{e=await r.json()}catch{}throw Error(e.error||'Wystąpił błąd');}return r.json();}
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function loadStats(){const stats=await request('/api/stats');$('statPeople').textContent=stats.people;$('statAcceptMax').textContent=stats.accept_max;$('statVolunteerPeople').textContent=stats.volunteer_people;}
async function load(){try{const params=new URLSearchParams({q:$('search').value,gender:$('filterGender').value,volunteers:$('filterVolunteers').value});const [loadedPeople]=await Promise.all([request('/api/people?'+params),loadStats()]);people=loadedPeople;render();}catch(e){alert(e.message)}}
function render(){
 $('count').textContent=people.length+' rekordów';$('empty').hidden=people.length!==0;
 $('rows').innerHTML=people.map(p=>`<tr class="${p.checked?'checked':''}">
 <td><strong>${esc(p.full_name)}</strong></td><td>${esc(p.address)}</td><td>${esc(p.postal_code)}</td><td>${esc(p.city)}</td>
 <td>${esc(p.phone)}</td><td>${esc(p.email)}</td><td>${esc(p.accept_min)}</td><td>${esc(p.accept_max)}</td>
 <td>${esc(p.lunch_dec_26)}</td><td>${esc(p.lunch_jan_1)}</td><td>${esc(p.gender)}</td>
 <td style="white-space:pre-wrap">${esc(p.notes)}${p.call_notes?`${p.notes?'\n\n':''}<em>Notatki z rozmowy telefonicznej:</em>\n${esc(p.call_notes)}`:''}</td>
 <td><input type="checkbox" aria-label="Oznacz ${esc(p.full_name)} jako sprawdzone" ${p.checked?'checked':''} onchange="setChecked(${p.id},this.checked)"></td>
 <td><button class="linklike" onclick="openChecklist(${p.id})">Kontakt</button></td>
 <td><button class="secondary small" onclick="editPerson(${p.id})">Edytuj</button> <button class="danger small" onclick="deletePerson(${p.id})">Usuń</button></td></tr>`).join('');
}
$('personForm').addEventListener('submit',async e=>{
 e.preventDefault();const id=$('id').value;const data={};fields.forEach(f=>data[f]=$(f).value.trim());
 try{await request(id?'/api/people/'+id:'/api/people',{method:id?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 resetForm();$('status').textContent='Zapisano.';setTimeout(()=>$('status').textContent='',2500);await load();
 }catch(err){alert(err.message)}
});
function editPerson(id){const p=people.find(x=>x.id===id);if(!p)return;$('id').value=id;fields.forEach(f=>$(f).value=p[f]??'');$('formTitle').textContent='Edytuj wpis';$('cancel').hidden=false;window.scrollTo({top:0,behavior:'smooth'});}
const callQuestions=[
 'Zapytaj, czy są jakieś zmiany względem tego, co wypełnili w ulotce.',
 'Czy mają w domu zwierzęta lub inne szczególne okoliczności, o których warto wiedzieć?',
 'Czy mogą przyjąć mężczyzn, kobiety, czy obie płcie (ewentualnie jakaś preferencja)?',
 'Potwierdź liczbę osób na obiad 1 stycznia (było to trochę niejasne – czy osoby mieszkające u nich też się wliczają).',
 'Zapytaj, czy istnieje możliwość przyjęcia już od 26 grudnia.',
 'Poinformuj ich o godzinie i dacie spotkania dla rodzin przyjmujących w parafii. (12 grudnia godzina 10.00)',
 'Zapytaj ich o godzinę 28-go, o której pielgrzymi mogą przyjść do ich domu.'
];
$('checklistQuestions').innerHTML=callQuestions.map(q=>`<li>${esc(q)}</li>`).join('');
function openChecklist(id){
 const p=people.find(x=>x.id===id);if(!p)return;
 $('checklistId').value=id;$('checklistName').textContent=p.full_name;
 fields.forEach(f=>{$('ck_'+f).value=p[f]??'';});
 $('call_notes').value=p.call_notes??'';
 $('checklistStatus').textContent='';$('checklistOverlay').hidden=false;
}
function closeChecklist(){$('checklistOverlay').hidden=true;}
$('checklistCancel').onclick=closeChecklist;
$('checklistOverlay').addEventListener('click',e=>{if(e.target===$('checklistOverlay'))closeChecklist();});
$('checklistForm').addEventListener('submit',async e=>{
 e.preventDefault();const id=$('checklistId').value;const data={};
 fields.forEach(f=>data[f]=$('ck_'+f).value.trim());
 data.call_notes=$('call_notes').value.trim();
 try{
  await request('/api/people/'+id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  $('checklistStatus').textContent='Zapisano.';await load();setTimeout(closeChecklist,500);
 }catch(err){alert(err.message)}
});
async function setChecked(id,checked){try{await request('/api/people/'+id+'/checked',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({checked})});const p=people.find(x=>x.id===id);if(p)p.checked=checked;render();}catch(e){alert(e.message);await load();}}
function resetForm(){$('personForm').reset();$('id').value='';$('formTitle').textContent='Dodaj osobę / gospodarstwo';$('cancel').hidden=true;}
$('cancel').onclick=resetForm;
async function deletePerson(id){if(!confirm('Czy na pewno usunąć ten rekord?'))return;try{await request('/api/people/'+id,{method:'DELETE'});await load();}catch(e){alert(e.message)}}
let timer;$('search').addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(load,180)});$('filterGender').addEventListener('change',load);$('filterVolunteers').addEventListener('change',load);load();
</script></body></html>"""

def backup_database():
    """Copy the existing database file to backups/ with a timestamped name."""
    if not DB.exists():
        return None
    BACKUP_DIR.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = BACKUP_DIR / f"kontakty-backup-{stamp}.db"
    shutil.copy2(DB, target)
    return target

def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS people (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL DEFAULT '', address TEXT DEFAULT '',
        postal_code TEXT DEFAULT '', city TEXT DEFAULT '', phone TEXT DEFAULT '',
        email TEXT DEFAULT '', accept_min TEXT DEFAULT '', accept_max TEXT DEFAULT '',
        lunch_dec_26 TEXT DEFAULT '', lunch_jan_1 TEXT DEFAULT '', lunch_jan_1_count TEXT DEFAULT '',
        gender TEXT NOT NULL DEFAULT 'Nie zaznaczono', checked INTEGER NOT NULL DEFAULT 0,
        notes TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    # Upgrade an older database without deleting its existing records.
    existing = {r[1] for r in c.execute("PRAGMA table_info(people)")}
    if "checked" not in existing:
        c.execute("ALTER TABLE people ADD COLUMN checked INTEGER NOT NULL DEFAULT 0")
    existing = {r[1] for r in c.execute("PRAGMA table_info(people)")}
    for name in FIELDS + [CALL_FIELD]:
        if name not in existing:
            default = "'Nie zaznaczono'" if name == "gender" else "''"
            c.execute(f"ALTER TABLE people ADD COLUMN {name} TEXT NOT NULL DEFAULT {default}")
    existing = {r[1] for r in c.execute("PRAGMA table_info(people)")}
    if "first_name" in existing and "last_name" in existing:
        c.execute("""UPDATE people SET full_name=TRIM(COALESCE(first_name,'') || ' ' || COALESCE(last_name,''))
                     WHERE COALESCE(full_name,'')=''""")
    if "street" in existing and "house_no" in existing:
        c.execute("""UPDATE people SET address=TRIM(COALESCE(street,'') || ' ' || COALESCE(house_no,''))
                     WHERE COALESCE(address,'')=''""")
    if "lunch_jan_1_count" in existing:
        c.execute("""UPDATE people
                     SET lunch_jan_1=CASE
                         WHEN lunch_jan_1='Tak' THEN COALESCE(lunch_jan_1_count,'')
                         WHEN lunch_jan_1='Nie' THEN '0'
                         ELSE lunch_jan_1
                     END
                     WHERE lunch_jan_1 IN ('Tak','Nie')""")
    c.commit()
    return c

class Handler(BaseHTTPRequestHandler):
    def send_bytes(self,data,content_type="application/json; charset=utf-8",status=200,extra=None):
        self.send_response(status);self.send_header("Content-Type",content_type)
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("Cache-Control","no-store")
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def json(self,obj,status=200):self.send_bytes(json.dumps(obj,ensure_ascii=False).encode("utf-8"),status=status)
    def body(self):
        n=int(self.headers.get("Content-Length","0"))
        if n>100000:raise ValueError("Dane są zbyt duże.")
        return json.loads(self.rfile.read(n) or b"{}")
    def do_GET(self):
        path=urlparse(self.path)
        if path.path=="/":return self.send_bytes(HTML.encode("utf-8"),"text/html; charset=utf-8")
        if path.path=="/api/people":
            params=parse_qs(path.query);q=params.get("q",[""])[0].strip()
            gender=params.get("gender",[""])[0]
            volunteers=params.get("volunteers",[""])[0]
            c=connect()
            try:
                conditions=[];values=[]
                if q:
                    like="%"+q+"%"; cols=["full_name","address","postal_code","city","phone","email","notes"]
                    conditions.append("("+" OR ".join(k+" LIKE ?" for k in cols)+")")
                    values.extend(like for _ in cols)
                if gender in GENDER_OPTIONS:
                    conditions.append("gender=?");values.append(gender)
                if volunteers in ("Tak","Nie"):
                    conditions.append("lunch_dec_26=?");values.append(volunteers)
                elif volunteers=="__empty":
                    conditions.append("(lunch_dec_26 IS NULL OR trim(lunch_dec_26)='')")
                where=" WHERE "+" AND ".join(conditions) if conditions else ""
                rows=c.execute("SELECT * FROM people"+where+" ORDER BY full_name",values).fetchall()
                return self.json([dict(r) for r in rows])
            finally:c.close()
        if path.path=="/api/stats":
            c=connect()
            try:
                rows=c.execute("SELECT accept_max,lunch_dec_26 FROM people").fetchall()
                accept_max=sum(int(row["accept_max"]) for row in rows
                               if str(row["accept_max"] or "").strip().isdigit())
                volunteer_people=sum(int(row["accept_max"]) for row in rows
                                     if row["lunch_dec_26"]=="Tak"
                                     and str(row["accept_max"] or "").strip().isdigit())
                return self.json({"people":len(rows),"accept_max":accept_max,
                                  "volunteer_people":volunteer_people})
            finally:c.close()
        if path.path=="/export.csv":
            c=connect()
            try:rows=c.execute("SELECT "+",".join(FIELDS)+",checked,created_at FROM people ORDER BY full_name").fetchall()
            finally:c.close()
            out=io.StringIO(newline="");w=csv.writer(out,delimiter=";")
            w.writerow(["Imię i nazwisko","Płeć","Adres, ulica i numer","Kod pocztowy","Miasto","Telefon","Adres e-mail",
                        "Mogę przyjąć – min","Mogę przyjąć – max","Mogę przyjąć wolontariuszy od 26 grudnia",
                        "Mogę przyjąć na obiad 1 stycznia","Uwagi","Sprawdzone","Data dodania"])
            for r in rows:w.writerow(list(r))
            return self.send_bytes(("\\ufeff"+out.getvalue()).encode("utf-8"),"text/csv; charset=utf-8",
                extra={"Content-Disposition":'attachment; filename="kontakty.csv"'})
        if path.path=="/backup":
            if not DB.exists():connect().close()
            return self.send_bytes(DB.read_bytes(),"application/octet-stream",
                extra={"Content-Disposition":'attachment; filename="kontakty-backup.db"'})
        return self.json({"error":"Nie znaleziono strony."},404)
    def save(self,ident=None):
        d=self.body();name=str(d.get("full_name","")).strip()
        if not name:return self.json({"error":"Imię i nazwisko są wymagane."},400)
        if str(d.get("lunch_dec_26","")).strip() not in ("Tak","Nie"):
            return self.json({"error":"Wybierz Tak lub Nie dla przyjmowania wolontariuszy od 26 grudnia."},400)
        lunch_jan_1=str(d.get("lunch_jan_1","")).strip()
        if lunch_jan_1 and (not lunch_jan_1.isdigit() or int(lunch_jan_1)<0):
            return self.json({"error":"Podaj liczbę obiadów na 1 stycznia: 0 lub większą liczbę całkowitą."},400)
        gender=str(d.get("gender","Nie zaznaczono")).strip() or "Nie zaznaczono"
        if gender not in GENDER_OPTIONS:
            return self.json({"error":"Nieprawidłowa wartość pola Płeć."},400)
        vals=[name,gender]+[str(d.get(k,"")).strip() for k in FIELDS[2:]]
        columns=list(FIELDS)
        if ident is not None and CALL_FIELD in d:
            columns=columns+[CALL_FIELD]
            vals=vals+[str(d.get(CALL_FIELD,"")).strip()]
        c=connect()
        try:
            duplicate_query = "SELECT id FROM people WHERE lower(trim(full_name))=lower(?)"
            duplicate_params = [name]
            if ident is not None:
                duplicate_query += " AND id<>?"
                duplicate_params.append(ident)
            if c.execute(duplicate_query+" LIMIT 1", duplicate_params).fetchone():
                return self.json({"error":f"Osoba „{name}” już istnieje w bazie."},409)
            if ident is None:
                cur=c.execute("INSERT INTO people ("+",".join(FIELDS)+") VALUES ("+",".join("?" for _ in FIELDS)+")",vals[:len(FIELDS)])
                c.commit();return self.json({"id":cur.lastrowid},201)
            cur=c.execute("UPDATE people SET "+",".join(k+"=?" for k in columns)+" WHERE id=?",vals+[ident]);c.commit()
            if not cur.rowcount:return self.json({"error":"Nie znaleziono rekordu."},404)
            return self.json({"ok":True})
        finally:c.close()
    def do_POST(self):
        if urlparse(self.path).path!="/api/people":return self.json({"error":"Nie znaleziono."},404)
        try:return self.save()
        except Exception as e:return self.json({"error":str(e)},400)
    def do_PUT(self):
        try:
            prefix="/api/people/";path=urlparse(self.path).path
            if not path.startswith(prefix):return self.json({"error":"Nie znaleziono."},404)
            return self.save(int(path[len(prefix):]))
        except Exception as e:return self.json({"error":str(e)},400)
    def do_PATCH(self):
        try:
            prefix="/api/people/";suffix="/checked";path=urlparse(self.path).path
            if not path.startswith(prefix) or not path.endswith(suffix):return self.json({"error":"Nie znaleziono."},404)
            ident=int(path[len(prefix):-len(suffix)])
            checked=self.body().get("checked")
            if not isinstance(checked,bool):return self.json({"error":"Nieprawidłowa wartość pola sprawdzenia."},400)
            c=connect()
            try:
                cur=c.execute("UPDATE people SET checked=? WHERE id=?",(int(checked),ident));c.commit()
                if not cur.rowcount:return self.json({"error":"Nie znaleziono rekordu."},404)
                return self.json({"ok":True})
            finally:c.close()
        except Exception as e:return self.json({"error":str(e)},400)
    def do_DELETE(self):
        try:
            ident=int(urlparse(self.path).path.rsplit("/",1)[-1]);c=connect()
            try:
                cur=c.execute("DELETE FROM people WHERE id=?",(ident,));c.commit()
                if not cur.rowcount:return self.json({"error":"Nie znaleziono rekordu."},404)
                return self.json({"ok":True})
            finally:c.close()
        except Exception as e:return self.json({"error":str(e)},400)
    def log_message(self,fmt,*args):print("%s - %s"%(self.address_string(),fmt%args))

if __name__=="__main__":
    backup_path=backup_database()
    if backup_path:print("Kopia zapasowa bazy zapisana jako:",backup_path)
    connect().close();url=f"http://{HOST}:{PORT}"
    print("Lokalna baza kontaktow dziala pod adresem:",url)
    print("Aby zakonczyc, zamknij to okno lub nacisnij Ctrl+C.")
    threading.Timer(1.0,lambda:webbrowser.open(url)).start()
    try:ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
    except KeyboardInterrupt:print("\nZakonczono.")
