"""Google AdSense: one display ad below the content of a guide page, for free readers only.

Dormant until the ad unit id is set (docs: README "Ads"). Read at build time, like
NEXT_PUBLIC_GA_ID in tools/i18n.py; CI builds the site, so the values come from the
workflow's environment (.github/workflows/site.yml), not from Vercel.

- NEXT_PUBLIC_ADSENSE_CLIENT: the publisher id, `ca-pub-` and digits; defaults to the
  site's own (DEFAULT_CLIENT). It is public, and on its own it only verifies the site
  with AdSense (VERIFY, the meta tag on every page, and /ads.txt): no ad shows.
- NEXT_PUBLIC_ADSENSE_SLOT: the id of the display ad unit, digits. Unset (or malformed),
  no page carries a slot, the loader is never written into a page, and the AdSense script
  is never requested.

Where a slot goes (tools/build.py, eligible()): a companion page that may be indexed,
after the module's own section and before the footer, so it is never inside a module,
never between a quiz question and its answer, and never inside a clinical explanation.
Not on the review modules (quiz, flashcards, glossary, sources), not on a noindex page
(an unreviewed translation), not on the hub, About, Privacy, Most read or 404 pages, and
not in the one-page artifact build. The companion's first page carries it below its unit list and
cards, well below the first screen.

The slot is a box with its height reserved (no layout shift as an ad arrives), labelled
"Advertisement" (the UI string ad.label) and set apart from the guide by a rule and space.
An unfilled slot collapses. The loader (LOADER) is added client-side by a small inline
script beside the slot, only after the one gate, adsAllowed(), says this reader may be
shown ads. There is no paid tier today, so the gate always allows; a future paid or
ad-free check goes in that one function, and a reader it refuses gets no slot and no
AdSense request.
"""
import html, os, re

DEFAULT_CLIENT = "ca-pub-6321241627304137"
_CLIENT = re.compile(r"ca-pub-\d+")
_SLOT = re.compile(r"\d+")

# modules that are tools rather than content: the reader's own state (quiz, flashcards),
# a search box (glossary) or a reference list (sources) never carries an ad
NO_SLOT_MODULES = frozenset({"quiz", "review", "glossary", "sources"})

# the hosts Google's ad script uses (Google's list for publishers who cannot use a CSP
# nonce), allowed in vercel.json's Content-Security-Policy; the same list as Gamatria's
CSP_HOSTS = (
    "https://pagead2.googlesyndication.com",
    "https://*.googlesyndication.com",
    "https://*.doubleclick.net",
    "https://www.google.com",
    "https://*.adtrafficquality.google",
    "https://www.googletagservices.com",
    "https://fundingchoicesmessages.google.com",
)


def client(env=os.environ):
    """The publisher id, or None when the configured value is malformed."""
    v = (env.get("NEXT_PUBLIC_ADSENSE_CLIENT") or "").strip() or DEFAULT_CLIENT
    return v if _CLIENT.fullmatch(v) else None


def slot(env=os.environ):
    """The ad unit id, or None when it is unset or malformed."""
    v = (env.get("NEXT_PUBLIC_ADSENSE_SLOT") or "").strip()
    return v if _SLOT.fullmatch(v) else None


def enabled(env=os.environ):
    """Whether pages carry ad slots: both ids set."""
    return client(env) is not None and slot(env) is not None


def ads_txt(env=os.environ):
    """/ads.txt: names Google as authorised to sell this site's inventory. f08c47fec0942fa0
    is Google's certification authority id, the same for every AdSense publisher."""
    c = client(env)
    return f"google.com, {c[3:]}, DIRECT, f08c47fec0942fa0\n" if c else None


def verify(env=os.environ):
    """The site-verification meta tag for every page's head: a tag, not the AdSense
    script, so verifying the site loads nothing."""
    c = client(env)
    return f'<meta name="google-adsense-account" content="{c}">\n' if c else ""


def script_src(c):
    return f"https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={c}"


def eligible(mid, indexed):
    """Whether a companion page for module MID carries a slot."""
    return indexed and mid not in NO_SLOT_MODULES


# Styles for a page with a slot. The colours are the companion's own (--line, --muted).
CSS = ("<style>.adslot{max-width:1120px;margin:56px auto 0;padding-top:12px;border-top:1px solid var(--line)}"
       ".adslot>p{margin:0 0 10px;font-size:12px;line-height:1.4;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}"
       ".adslot>div{min-height:280px;overflow:hidden}.adslot ins{display:block}"
       ".adslot:has(ins[data-ad-status=unfilled]){display:none}</style>\n")

# The loader, right after the slot. adsAllowed() is the one gate: today every reader may be
# shown ads (there is no paid tier); a paid or ad-free check goes there and nowhere else.
# A blocked script, or one that hasn't started within 8 s, takes the box away with it.
# file: pages are tools/smoke.py and tools/prerender.py, which must not reach Google.
LOADER = """<script>
(function(){
  function adsAllowed(){return Promise.resolve(true)}
  var box=document.currentScript.previousElementSibling;
  if(location.protocol==='file:')return;
  adsAllowed().then(function(ok){
    if(!ok){box.remove();return}
    if(document.querySelector('script[data-adsense]'))return;
    var s=document.createElement('script'),done=false;
    function giveUp(){if(!done){done=true;box.remove()}}
    s.onload=function(){if(!done){done=true;(window.adsbygoogle=window.adsbygoogle||[]).push({})}};
    s.onerror=giveUp;setTimeout(giveUp,8000);
    s.async=true;s.src=%SRC%;s.crossOrigin='anonymous';
    s.setAttribute('data-adsense','');document.head.appendChild(s);
  },function(){box.remove()});
})();
</script>
"""


def slot_html(label, env=os.environ):
    """The slot and its loader, or "" while ads are off."""
    c, s = client(env), slot(env)
    if not (c and s): return ""
    return (f'<div class="adslot" data-ad><p>{html.escape(label, quote=False)}</p><div>'
            f'<ins class="adsbygoogle" data-ad-client="{c}" data-ad-slot="{s}" data-ad-format="auto" '
            f'data-full-width-responsive="true"></ins></div></div>\n'
            + LOADER.replace("%SRC%", "'" + script_src(c) + "'"))


_ON = re.compile(r"<!--ads:on-->(.*?)<!--/ads:on-->\n?", re.S)
_OFF = re.compile(r"<!--ads:off-->(.*?)<!--/ads:off-->\n?", re.S)


def choose(text, env=os.environ):
    """TEXT with its <!--ads:on-->…<!--/ads:on--> blocks kept and <!--ads:off-->… blocks
    dropped while ads are on, and the other way round while they are off (the Privacy and
    About pages say what is true of the site as built)."""
    on = enabled(env)
    text = _ON.sub(lambda m: m.group(1) if on else "", text)
    return _OFF.sub(lambda m: "" if on else m.group(1), text)
