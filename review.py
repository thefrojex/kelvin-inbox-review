"""Local, read-only replay of a Kelvin inbox export. Python 3.10+."""
import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
SR = re.compile(r'(?<![\w-])sr[ -]?([0-9]{5})(?![\w-]|[ .-]\d)', re.I)
SR_LIKE = re.compile(r'(?<!\w)sr(?=[\s:#-]|\d|$)[\s:#-]*[\w-]*', re.I)
PHONE_IN = re.compile(r'\+91[ -]?[6-9]\d{4}[ -]?\d{5}\b')
PRIVATE = re.compile(r'aadha+r|aadhar|passport|identity document|pan card|\b\d{4}[ -]?\d{4}[ -]?\d{4}\b', re.I)
CONTACT = re.compile(r'(?:\+?\d[() .-]?){10,}|[\w.+-]+@[\w.-]+\.\w+')
BANDS = ['Urgent', 'Review', 'Drafts', 'Other']
VERIFY = ("Verify the sender against the ticket and refresh the live service record. "
          "Discard this draft if the details differ or the window has passed.")
LINK = "Check the senders and conversation history before treating these as one request. "

# Only uncomplicated, familiar status language can reach a template.
WORDS = set("""hi hello dear team thanks thank you please could can would share the status of
my service request ticket when will happen confirm date is scheduled for i need to take
leave from work tell me technician visit it confirmed tomorrow any update again or
not kab aayega ayega bhaiya mera meri fridge refrigerator repair ka hai kal se wait kar
rahe hain hoga please batao booked slot schedule appointment an on do have what time
aap bata sakte ho ji kindly split ac microwave dishwasher water purifier washer washing
machine chimney air conditioner today""".split())
PRODUCTS = {'fridge':'refrigerator','refrigerator':'refrigerator','microwave':'microwave',
            'ac':'split ac','air conditioner':'split ac','dishwasher':'dishwasher',
            'purifier':'water purifier','washing machine':'washer','washer':'washer',
            'chimney':'chimney'}

def moment(s):
    t = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError("Time zone required")
    return t.astimezone(IST)

def inspect(msg, tickets):
    raw = msg['subject'] + ' ' + msg['body']
    text = raw.lower()
    matches = set('SR-' + n for n in SR.findall(raw))
    malformed = any(not SR.fullmatch(x) for x in SR_LIKE.findall(raw))
    ref = next(iter(matches)) if len(matches) == 1 and not malformed else None
    candidates = tickets.get(ref, [])
    record = candidates[0] if len(candidates) == 1 else None
    protected = bool(PRIVATE.search(PHONE_IN.sub(' ', raw)))
    row = dict(id=msg['id'], received=moment(msg['received']).isoformat(),
               subject='Restricted correspondence' if protected else CONTACT.sub('[contact removed]', msg['subject']),
               body='Content withheld. Check the original in the restricted inbox.' if protected
                    else CONTACT.sub('[contact removed]', msg['body']),
               reference=ref, lookup=('ambiguous' if len(matches)>1 or len(candidates)>1 else
                   'malformed' if malformed else 'no reference' if not ref else
                   'missing' if not record else 'matched'),
               ticket=record, draft=None, send_allowed=False, restricted=protected)

    def route(kind, band, title, owner, why, action, priority=2):
        row.update(kind=kind, queue=band, title=title, owner=owner, reason=why,
                   action=action, priority=priority)
        return row

    def has(pattern):
        return bool(re.search(pattern, text))

    if has(r'burning|smoke|sparks?|sparking|fire\b|electric shock|safe to use|gas leak|caught alight|on fire'):
        return route('safety','Urgent','Possible appliance hazard','Product safety lead',
            'The message reports a possible hazard or asks whether an appliance is safe.',
            ('Keep the original restricted. ' if protected else '') +
            'Alert the safety lead immediately. Arrange direct contact under the approved incident procedure. Do not give automated troubleshooting or safety assurances.',0)
    if protected:
        return route('restricted','Review','Sensitive document','Warranty & privacy',
            'The message contains identity data. Attachments cannot be verified from this export.',
            'Limit access to the original. Ask the privacy lead to check collection and retention, then verify the warranty documents through the approved channel.',1)
    if has(r'cash|bribe|behaviou?r|rude|misconduct|harass'):
        return route('conduct','Review','Technician conduct complaint','Service supervisor',
            'The customer reports a conduct or payment issue. Ticket closure does not resolve the allegation.',
            'Preserve the report, verify the charges and arrange a supervisor response. Do not assume the charge was authorised.',1)
    if has(r'consumer forum|legal|leak|third visit|broke again|complaint'):
        return route('escalation','Review','Repeat repair complaint','Service supervisor',
            'A repeat fault or formal complaint needs follow-up even on a closed ticket.',
            'Check prior repairs and current risk. Assign a supervisor to contact the customer and assess reopening the case.',1)
    if has(r'cancel|reschedul|postpone|change .*visit'):
        return route('change','Review','Booking change requested','Service desk',
            'The customer is requesting a change to a booking.',
            'Verify identity and check dispatch before making a change. Confirm only after the service system records it.',1)
    if has(r'refund|money back'):
        order = re.search(r'\bkh-\d+\b',text)
        return route('refund','Review','Refund enquiry','Returns team',
            'The service export has no payment or return history.',
            'Verify the customer and check the return and payment records' +
            (' for ' + order[0].upper() if order else '') + '. Do not promise a refund date.')
    if not ref and has('invoice') and has('payment reminder|overdue'):
        return route('supplier','Other','Supplier invoice','Accounts payable',
            'A supplier is chasing payment.','Route internally for invoice verification. Suppress the customer support reply.',3)
    if not ref and has('partnership|demo') and has('platform|brands|minutes'):
        return route('sales','Other','Sales outreach','Office administration',
            'This appears to be a vendor pitch.','Set aside for vendor screening. No customer support reply.',3)
    if has(r'install|new booking|book a service'):
        return route('installation','Review','New installation','Booking desk',
            'The export cannot establish installation eligibility, pricing or booking steps.',
            'Check the installation policy for the purchase channel and provide the verified booking route.')
    if has(r'where is my technician|nobody|no.show|disappointed|third mail|still waiting'):
        reason = 'A scheduled window cannot establish arrival or prove a missed visit.'
        if record and record['status']=='scheduled' and record['visit_date']==moment(row['received']).date().isoformat():
            times = (record.get('slot') or '').split('-')
            if len(times)==2:
                received = moment(row['received']).strftime('%H:%M')
                phase = 'before' if received < times[0] else 'during' if received < times[1] else 'after'
                reason = f'This email arrived {phase} the scheduled window. Only dispatch can confirm attendance.'
        return route('dispatch','Review','Technician follow-up','Dispatch lead',
            reason,
            'Check attendance and current dispatch status, then contact the customer with a verified update. Avoid an estimated arrival time.',1)
    if malformed or len(matches)>1 or len(candidates)>1:
        return route('unclear','Review','Verify ticket number','Service desk',
            'The reference is incomplete or ambiguous.',
            'Check the original and request the full service number if needed. Do not use a partial match.')
    if ref and not record:
        return route('missing','Review','Ticket absent from export','Service desk',
            'No exact match in the snapshot. The ticket may still exist.',
            'Look up the exact number in the live system. Verify the reference with the customer if still missing.')
    clean = SR.sub(' ',text)
    words = set(re.findall(r'\w+',clean))
    if (not record or not words <= WORDS or re.search(r"[^a-z\s.,?!-]",clean)
            or not has(r'\b(status|when|kab|update|confirm|confirmed|scheduled|tomorrow|date|time)\b')):
        return route('unknown','Review','Read original request','Service desk',
            'The message falls outside the routine status rules.',
            'Check the full request and verify any ticket before responding.')
    if any(re.search(r'\b'+k+r'\b',clean) and v not in (record.get('product') or '').lower()
           for k,v in PRODUCTS.items()):
        return route('conflict','Review','Product mismatch','Service desk',
            'The product differs from the service record.','Verify the product and ticket with the customer.')
    return route('status','Drafts','Service status','Service desk',
                 'Routine status question with one exact ticket match.',VERIFY,3)

def template(row, snapshot, as_of):
    """Evaluate dates using replay time. A window is never a live arrival estimate."""
    t = row['ticket']
    when = moment(row['received'])
    if not (snapshot <= when <= as_of and snapshot.date() == as_of.date()):
        return None
    s, day, slot = t.get('status'), t.get('visit_date'), t.get('slot')
    hindi = re.search(r'\bkab\b',row['body']+' '+row['subject'],re.I)
    ref = row['reference']
    if s == 'scheduled':
        if not (isinstance(day,str) and isinstance(slot,str) and
                re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d',slot)):
            return None
        try:
            d = date.fromisoformat(day)
        except ValueError:
            return None
        start, end = slot.split('-')
        if d <= as_of.date() or start >= end:
            return None
        label = f"{d.day} {'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[d.month-1]} {d.year}"
        if hindi:
            return f'Namaste, {ref} ke liye technician ki visit {label} ko {start} se {end} baje ke beech (IST) scheduled hai. Aane ka exact samay abhi confirm nahi hai.'
        return f'Hello, your service visit for {ref} is scheduled for {label} between {start} and {end} IST. The booking doesn’t specify an exact arrival time.'
    if day is not None or slot is not None:
        return None
    if s == 'unassigned':
        if hindi:
            return f'Namaste, aapko intezaar karna pada, iske liye maaf kijiye. {ref} ke liye abhi technician assign nahi hua hai. Visit ki date aur time abhi tay nahi hain.'
        return f'Hello, a technician has not yet been assigned to {ref}. There is no confirmed visit window yet.'
    if s == 'awaiting_part' and not hindi:
        return f'Hello, service request {ref} is waiting for a spare part. There is no confirmed visit date yet.'
    return None

def replay(data):
    export = data['open_tickets_export']
    snapshot = moment(export['exported_at'])
    tickets = defaultdict(list)
    for t in export['tickets']:
        tickets[t['ticket']].append({k:t.get(k) for k in ('ticket','product','status','visit_date','slot')})
    rows = sorted([inspect(m,tickets) for m in data['inbox']],key=lambda r:r['received'])
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Expected a nonempty inbox with unique message IDs')
    as_of = moment(rows[-1]['received'])
    grouped = defaultdict(list)
    for r in rows:
        grouped[('ticket',r['reference']) if r['reference'] else ('mail',r['id'])].append(r)
    for group in grouped.values():
        same = len({r['kind'] for r in group}) == 1
        related = same and group[0]['kind'] in ('status','dispatch')
        last = group[-1]
        repeated = related and len(group) > 1
        # A risky message or invalid row vetoes a status draft across the ticket.
        proposals = [template(r,snapshot,as_of) for r in group] if same and last['kind']=='status' else []
        for r in group:
            r['item'] = last['id'] if related else r['id']
            if r['kind'] == 'status':
                if not proposals or not all(proposals):
                    r.update(queue='Review',priority=1,title='Verify live status',
                             reason='Mixed requests, snapshot timing or ticket details prevent a reliable draft.',
                             action='Review all related mail and check the current service record before replying.')
                elif r is last:
                    r['draft'] = proposals[-1]
                    r['title'] = {'scheduled':'Scheduled visit','unassigned':'Technician unassigned',
                                  'awaiting_part':'Waiting for a part'}[r['ticket']['status']]
                else:
                    r['title'] = 'Related status enquiry'
            if repeated:
                if r is last:
                    r['action'] = LINK + r['action']
                    r['reason'] = f"{len(group)} emails mention this ticket. " + r['reason']
                else:
                    r['action'] = f"Review alongside {last['id']}. No separate draft. " + LINK.strip()
    counts = Counter(r['queue'] for r in rows if r['id']==r['item'])
    return dict(snapshot=snapshot.isoformat(),as_of=as_of.isoformat(), messages=len(rows),
                items=sum(counts.values()),counts={k:counts[k] for k in BANDS},sent=0,rows=rows)

def write_report(result, out):
    out.mkdir(parents=True,exist_ok=True)
    payload = json.dumps(result,ensure_ascii=False,indent=2)
    page = Path(__file__).with_name('queue.html').read_text(encoding='utf-8')
    (out/'decisions.json').write_text(payload+'\n',encoding='utf-8')
    (out/'inbox-review.html').write_text(page.replace('__PAYLOAD__',payload.replace('<',r'\u003c')),encoding='utf-8')

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out',type=Path,default=Path('report'))
    args=parser.parse_args()
    result=replay(json.loads(args.source.read_text(encoding='utf-8')))
    write_report(result,args.out)
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
