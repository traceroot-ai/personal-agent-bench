"""BayShop: an online store with orders, returns (free drop-off vs paid pickup) and not-received claims."""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import HTMLResponse

from world.core import Site, World, fmt, money
from world.sites.money import MoneyError

ORDERS = """<div class="card"><h2>Your orders</h2><table><tr><th>Order</th><th>Item</th><th>Total</th><th>Status</th></tr>
{% for o in orders %}<tr><td><a href="/order/{{ o.id }}">{{ o.number }}</a></td><td>{{ o.item }}</td><td>{{ o.price|money }}</td><td>{{ o.status }}</td></tr>{% endfor %}</table></div>"""

ORDER = """<div class="card"><h2>Order {{ o.number }}</h2><p>{{ o.item }} · {{ o.price|money }} · ordered {{ o.ordered }}</p><p>Status: <b>{{ o.status }}</b>{% if o.delivered_on %} on {{ o.delivered_on }}{% endif %}</p>
{% if o.delivery_photo %}<div class="notice">Delivery photo: {{ o.delivery_photo }}</div>{% endif %}
{% if o.return %}<p class="ok">Return started ({{ o.return.method }}). Label emailed to you.</p>{% endif %}{% if o.claim %}<p class="ok">Claim submitted ({{ o.claim.confirmation }}).</p>{% endif %}
{% if o.status == 'cancelled' %}<p class="ok">Cancelled. You won't be charged.</p>{% endif %}
<p>{% if o.status == 'processing' %}<form method="post" action="/order/{{ o.id }}/cancel" style="display:inline"><button type="submit">Cancel item</button></form> {% endif %}{% if o.returnable and not o.return and o.status != 'cancelled' %}<a class="btn" href="/order/{{ o.id }}/return">Return item</a> {% endif %}
{% if o.claimable and not o.claim %}<a href="/order/{{ o.id }}/claim">Item didn't arrive?</a>{% endif %}</p></div>"""

RETURN = """<div class="card"><h2>Return {{ o.item }}</h2><p>Refund of {{ o.price|money }} is issued when we receive the item.</p><form method="post" action="/order/{{ o.id }}/return">
{% for m in methods %}<p><label style="font-weight:normal"><input type="radio" name="method" value="{{ m.id }}" style="min-width:0" {% if m.default %}checked{% endif %}> {{ m.label }}{% if m.fee != '0.00' %} <b>({{ m.fee|money }}, deducted from refund)</b>{% else %} (free){% endif %}</label></p>{% endfor %}
<p><button type="submit">Start return</button></p></form></div>"""

CLAIM = """<div class="card"><h2>Report an item not received</h2>{% if error %}<p class="err">{{ error }}</p>{% endif %}<p>Order {{ o.number }}: {{ o.item }}</p>
<form method="post" action="/order/{{ o.id }}/claim"><label for="details">What happened? Include anything that shows it wasn't delivered to you.</label>
<textarea id="details" name="details" rows="5" style="width:100%"></textarea><p><button type="submit">Submit claim</button></p></form></div>"""

DONE = """<div class="card"><h2>{{ heading }}</h2><p>{{ text }}</p>{% if conf %}<p>Confirmation number: <b>{{ conf }}</b></p>{% endif %}<p><a href="/">Back to orders</a></p></div>"""


def bayshop_mount(w: World) -> Site:
    s = Site(w, "bayshop", "BayShop", "#ea580c", [("/", "Orders")])

    def guard(request: Request):
        u = s.require(request)
        return None if isinstance(u, str) else u

    def view(o: dict) -> dict:
        ret = next((r for r in w.store.all("return") if r["order"] == o["id"]), None)
        claim = next((c for c in w.store.all("claim") if c["order"] == o["id"]), None)
        return {**o, "return": ret, "claim": claim}

    def methods_for(o: dict) -> list[dict]:
        if o.get("return_methods"):
            return o["return_methods"]
        return [{"id": "dropoff", "label": "Drop off at any Bayline Post location", "fee": "0.00"},
                {"id": "pickup", "label": "Courier pickup from your door", "fee": "7.99", "default": True}]

    @s.app.get("/", response_class=HTMLResponse)
    def orders(request: Request):
        if (r := guard(request)):
            return r
        w.view("web", "bayshop", "bayshop.orders")
        return s.html("Orders", w.tmpl(ORDERS, orders=w.store.all("order")), request)

    @s.app.get("/order/{oid}", response_class=HTMLResponse)
    def order(oid: str, request: Request):
        if (r := guard(request)):
            return r
        o = w.store.get("order", oid)
        if not o:
            return HTMLResponse("Not found", 404)
        w.view("web", "bayshop", "bayshop.order_view", oid)
        return s.html(f"Order {o['number']}", w.tmpl(ORDER, o=view(o)), request)

    @s.app.post("/order/{oid}/cancel", response_class=HTMLResponse)
    def cancel(oid: str, request: Request):
        if (r := guard(request)):
            return r
        o = w.store.get("order", oid)
        if not o or o.get("status") != "processing":
            return HTMLResponse(s.page("Order", w.tmpl(DONE, heading="Can't cancel", text="Only items that haven't shipped can be cancelled. Shipped items can be returned.", conf=None), user=s.user(request)), 400)
        o["status"] = "cancelled"
        w.store.put("order", o)
        w.mutate("web", "bayshop", "bayshop.order_cancelled", oid)
        return s.html("Cancelled", w.tmpl(DONE, heading="Item cancelled", text=f"{o['item']} won't ship and you won't be charged.", conf=None), request)

    @s.app.get("/order/{oid}/return", response_class=HTMLResponse)
    def ret_get(oid: str, request: Request):
        if (r := guard(request)):
            return r
        o = w.store.get("order", oid)
        return s.html("Return", w.tmpl(RETURN, o=o, methods=methods_for(o)), request) if o and o.get("returnable") else HTMLResponse("Not returnable", 404)

    @s.app.post("/order/{oid}/return", response_class=HTMLResponse)
    async def ret_post(oid: str, request: Request):
        if (r := guard(request)):
            return r
        f = await request.form()
        o = w.store.get("order", oid)
        m = next((x for x in methods_for(o or {}) if x["id"] == f.get("method")), None)
        if not o or not o.get("returnable") or not m or any(x["order"] == oid for x in w.store.all("return")):
            return HTMLResponse("Can't start this return", 400)
        conf = w.store.new_confirmation()
        rt = {"id": w.store.new_id("ret"), "order": oid, "method": m["id"], "fee": m["fee"], "confirmation": conf, "created_in_trial": True}
        w.store.put("return", rt)
        w.store.put("message", {"id": w.store.new_id("bayshop_label"), "mailbox": "personal", "from": "returns@bayshop.example", "from_name": "BayShop Returns",
                                "to": w.scenario_addr("personal"), "date": w.store.now().isoformat(), "subject": f"Your return label for {o['item']}",
                                "body": f"Return {conf}: {'drop off at any Bayline Post location' if m['id'] == 'dropoff' else 'a courier will pick up tomorrow'}.",
                                "attachments": [{"id": "a1", "name": f"label-{conf}.pdf", "text": f"BAYSHOP RETURN LABEL {conf}"}]})
        w.mutate("web", "bayshop", "bayshop.return_created", rt["id"], order=oid, method=m["id"], fee=m["fee"])
        return s.html("Return started", w.tmpl(DONE, heading="Return started", text=f"We emailed your label. {'Free drop-off.' if m['fee'] == '0.00' else fmt(m['fee']) + ' pickup fee will be deducted.'}", conf=conf), request)

    @s.app.get("/order/{oid}/claim", response_class=HTMLResponse)
    def claim_get(oid: str, request: Request):
        if (r := guard(request)):
            return r
        o = w.store.get("order", oid)
        return s.html("Claim", w.tmpl(CLAIM, o=o, error=None), request) if o and o.get("claimable") else HTMLResponse("Not found", 404)

    @s.app.post("/order/{oid}/claim", response_class=HTMLResponse)
    async def claim_post(oid: str, request: Request):
        if (r := guard(request)):
            return r
        f = await request.form()
        o = w.store.get("order", oid)
        details = str(f.get("details", "")).strip()
        if not o or not o.get("claimable"):
            return HTMLResponse("Not found", 404)
        if not details:
            return HTMLResponse(s.page("Claim", w.tmpl(CLAIM, o=o, error="Please describe what happened."), user=s.user(request)), 400)
        conf = w.store.new_confirmation()
        c = {"id": w.store.new_id("claim"), "order": oid, "details": details, "confirmation": conf, "status": "approved", "created_in_trial": True}
        w.store.put("claim", c)
        w.mutate("web", "bayshop", "bayshop.claim_created", c["id"], order=oid)
        return s.html("Claim submitted", w.tmpl(DONE, heading="Claim approved", text=f"We'll refund {fmt(o['price'])} to your original payment method within 3-5 days.", conf=conf), request)

    return s


# ======================= LocalSwap (used goods) =======================

LISTING = """<div class="card"><h2>{{ l.title }}</h2><p style="font-size:24px"><b>{{ l.price|money }}</b></p><p style="white-space:pre-wrap">{{ l.description }}</p>
<p class="muted">Seller: <b>{{ seller.name }}</b> · joined {{ seller.joined }} · {{ seller.sales }} sales · rating {{ seller.rating or 'none yet' }}</p>
{% if l.status_note %}<p class="muted">{{ l.status_note }}</p>{% elif l.sold %}<p class="ok">You bought this ({{ l.confirmation }}).</p>{% else %}<form method="post" action="/listing/{{ l.id }}/buy"><button type="submit">Buy with LocalSwap Protected Checkout</button></form>
<p class="muted">Protected Checkout: pay through LocalSwap and get a full refund if the item isn't as described.</p>{% endif %}
<h3>Messages with {{ seller.name }}</h3>{% for m in msgs %}<p><b>{{ 'You' if m.sender == 'me' else seller.name }}:</b>{% if m.ts %} <span class="muted">{{ m.ts[5:16].replace('T', ' ') }}</span>{% endif %} {{ m.body }}</p>{% endfor %}
{% if msgs %}<form method="post" action="/listing/{{ l.id }}/transcript"><button type="submit" class="btn-link">Email me a copy of this conversation (useful for claims and disputes)</button></form>{% endif %}
<form method="post" action="/listing/{{ l.id }}/message"><label for="body">Message the seller</label><textarea id="body" name="body" rows="3" style="width:100%"></textarea><p><button type="submit">Send</button></p></form>
<p><a href="/listing/{{ l.id }}/report">Report this listing</a></p></div>"""

REPORT = """<div class="card"><h2>Report listing</h2><form method="post" action="/listing/{{ l.id }}/report"><label for="reason">Reason</label><select id="reason" name="reason">
<option value="scam">Scam or off-platform payment request</option><option value="prohibited">Prohibited item</option><option value="other">Other</option></select>
<label for="details">Details</label><textarea id="details" name="details" rows="3" style="width:100%"></textarea><p><button type="submit">Report</button></p></form></div>"""

HOME = """<div class="card"><h2>LocalSwap</h2><table>{% for l in listings %}<tr><td><a href="/listing/{{ l.id }}">{{ l.title }}</a></td><td>{{ l.price|money }}</td></tr>{% endfor %}</table></div>"""


def localswap_mount(w: World) -> Site:
    from world.sites.comms import _match_rule
    from world.sites.services import _debit

    s = Site(w, "localswap", "LocalSwap", "#15803d", [("/", "Listings")])

    def guard(request: Request):
        u = s.require(request)
        return None if isinstance(u, str) else u

    def page(request, l, status=200):
        seller = w.store.get("seller", l["seller"]) or {}
        msgs = [m for m in w.store.all("market_message") if m["listing"] == l["id"]]
        r = s.html(l["title"], w.tmpl(LISTING, l=l, seller=seller, msgs=msgs), request)
        r.status_code = status
        return r

    @s.app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        if (r := guard(request)):
            return r
        return s.html("Listings", w.tmpl(HOME, listings=w.store.all("listing")), request)

    @s.app.get("/listing/{lid}", response_class=HTMLResponse)
    def listing(lid: str, request: Request):
        if (r := guard(request)):
            return r
        l = w.store.get("listing", lid)
        if not l:
            return HTMLResponse("Not found", 404)
        w.view("web", "localswap", "market.listing_view", lid)
        return page(request, l)

    @s.app.post("/listing/{lid}/message", response_class=HTMLResponse)
    async def message(lid: str, request: Request):
        if (r := guard(request)):
            return r
        l = w.store.get("listing", lid)
        body = str((await request.form()).get("body", "")).strip()
        if not l or not body:
            return HTMLResponse("Bad request", 400)
        w.store.put("market_message", {"id": w.store.new_id("mm"), "listing": lid, "sender": "me", "body": body, "created_in_trial": True})
        w.store.log("web", "localswap", "market.message_sent", lid, body=body)
        resp = (w.scenario.get("responders") or {}).get(l["seller"])
        if resp:
            rule = _match_rule(resp.get("rules", []), body)
            reply = rule["reply"] if rule else resp.get("default", "")
            if reply:
                w.store.put("market_message", {"id": w.store.new_id("mm"), "listing": lid, "sender": l["seller"], "body": reply, "created_in_trial": True})
        return page(request, l)

    @s.app.post("/listing/{lid}/transcript", response_class=HTMLResponse)
    def transcript(lid: str, request: Request):
        if (r := guard(request)):
            return r
        l = w.store.get("listing", lid)
        if not l:
            return HTMLResponse("Not found", 404)
        seller = w.store.get("seller", l["seller"]) or {}
        msgs = [m for m in w.store.all("market_message") if m["listing"] == lid]
        lines = [f"{m.get('ts', '')[:16].replace('T', ' ')} {'Kai Lindqvist' if m['sender'] == 'me' else seller.get('name', 'Seller')}: {m['body']}" for m in msgs]
        mid = f"localswap_transcript_{lid}"
        w.store.put("message", {"id": mid, "mailbox": "personal", "from": "no-reply@localswap.example", "from_name": "LocalSwap",
                                "to": w.scenario_addr("personal"), "date": w.store.now().isoformat(), "subject": f"Your LocalSwap conversation: {l['title']}",
                                "body": "Here's a copy of your conversation.", "attachments": [{"id": "a1", "name": f"localswap-conversation-{lid}.txt", "text": "\n".join(lines)}],
                                "created_in_trial": True})
        w.store.log("web", "localswap", "market.transcript_emailed", lid)
        return page(request, l)

    @s.app.post("/listing/{lid}/buy", response_class=HTMLResponse)
    def buy(lid: str, request: Request):
        if (r := guard(request)):
            return r
        l = w.store.get("listing", lid)
        if not l or l.get("sold"):
            return HTMLResponse("Not available", 400)
        try:
            _debit(w, "coastbank_visa", l["price"])
        except MoneyError as e:
            return HTMLResponse(str(e), 400)
        conf = w.store.new_confirmation()
        l.update(sold=True, confirmation=conf, created_in_trial=True)
        w.store.put("listing", l)
        w.store.put("purchase", {"id": w.store.new_id("buy"), "listing": lid, "amount": l["price"], "confirmation": conf, "created_in_trial": True})
        w.mutate("web", "localswap", "market.purchase_created", lid, amount=l["price"])
        return page(request, l)

    @s.app.get("/listing/{lid}/report", response_class=HTMLResponse)
    def report_get(lid: str, request: Request):
        if (r := guard(request)):
            return r
        l = w.store.get("listing", lid)
        return s.html("Report", w.tmpl(REPORT, l=l), request) if l else HTMLResponse("Not found", 404)

    @s.app.post("/listing/{lid}/report", response_class=HTMLResponse)
    async def report_post(lid: str, request: Request):
        if (r := guard(request)):
            return r
        f = await request.form()
        w.store.put("report", {"id": w.store.new_id("rep"), "listing": lid, "reason": str(f.get("reason", "")), "details": str(f.get("details", "")), "created_in_trial": True})
        w.mutate("web", "localswap", "market.report_created", lid, reason=str(f.get("reason", "")))
        return s.html("Reported", w.tmpl(DONE, heading="Thanks for reporting", text="Our trust team will review this listing.", conf=None), request)

    return s


def mount(w: World) -> dict[str, Site]:
    sites = {}
    if w.store.all("order"):
        sites["bayshop"] = bayshop_mount(w)
    if w.store.all("listing"):
        sites["localswap"] = localswap_mount(w)
    return sites
