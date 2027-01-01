/* Beginner course shown in the Learn tab. Plain HTML strings with small SVG diagrams. */
const svg = (body, h = 170) => `<div class="diagram"><svg viewBox="0 0 600 ${h}" width="100%" style="max-width:600px">
  <style>.p{fill:none;stroke:#111827;stroke-width:2.5}.g{stroke:#16a34a;stroke-width:1.5;stroke-dasharray:5 4}
  .r{stroke:#dc2626;stroke-width:1.5;stroke-dasharray:5 4}.t{font:12px Segoe UI,sans-serif;fill:#374151}
  .v{fill:#c7d2fe}</style>${body}</svg></div>`;

const LEARN = [
{id: "start", title: "1. Start here", html: `
<p>This tool scans <b>newly listed NSE stocks</b> every evening and looks for four chart patterns that often come
before a strong move. It also scores each stock for <b>manipulation risk</b>, so you can tell a genuine breakout from an
operator trap.</p>
<h4>Your learning path</h4>
<ol>
  <li><b>Week 1–2:</b> read sections 2 and 3 (candles, volume, trend). Open any 5 stocks in the Chart tab and just look.</li>
  <li><b>Week 3–4:</b> learn one pattern at a time (sections 4–7). For each, open the past breakouts in the
      <b>Backtest</b> tab and study 10 winners and 10 losers. What was different?</li>
  <li><b>Month 2:</b> learn the warning signs (section 8), when to buy and sell (section 9) and risk rules (section 10).</li>
  <li><b>Month 2–4:</b> paper-trade. Write down every setup you would take, with entry, stop and target, <i>before</i> it happens.</li>
  <li>Only then use small real money, and follow the checklist (section 11) every time.</li>
</ol>
<h4>Daily routine (15 minutes, after 4 pm)</h4>
<ol><li>Click <b>Run new scan</b> (the day's prices are final after the close).</li>
<li>Check the <b>Market</b> banner. If it says pullback or downtrend, be extra careful.</li>
<li><b>My Trades</b> first: act on any <span class="act EXIT">Exit now</span> or <span class="act BOOK_HALF">Book half</span> badge.</li>
<li>Then the <b>In buy zone now</b> and <b>Get ready</b> cards. Skip anything with <b>High</b> risk.</li>
<li>Open each chart and read the <b>Trade plan</b> box: buy zone, stop, targets, number of shares.</li>
<li>For “Get ready” stocks, set a price alert at the pivot in your broker app.</li></ol>
<div class="tip">Try it now: open <a href="#" data-open="DIFFNKG" data-date="2025-07-15">Diffusion Engineers' cup &amp; handle (July 2025)</a>, the pattern you spotted yourself.</div>`},

{id: "candles", title: "2. Candles & volume", html: `
${svg(`<line x1="120" y1="20" x2="120" y2="150" stroke="#16a34a" stroke-width="2"/><rect x="100" y="45" width="40" height="70" fill="#16a34a"/>
<text class="t" x="150" y="24">High</text><text class="t" x="150" y="50">Close</text><text class="t" x="150" y="118">Open</text><text class="t" x="150" y="152">Low</text>
<text class="t" x="85" y="168">Green: closed UP</text>
<line x1="420" y1="20" x2="420" y2="150" stroke="#dc2626" stroke-width="2"/><rect x="400" y="45" width="40" height="70" fill="#dc2626"/>
<text class="t" x="450" y="50">Open</text><text class="t" x="450" y="118">Close</text><text class="t" x="385" y="168">Red: closed DOWN</text>`, 175)}
<ul>
<li>Each candle is <b>one day</b> (on the daily chart): open, high, low, close.</li>
<li>The thin lines (wicks) show how far price went but could not stay. A long upper wick = sellers pushed it back down.</li>
<li><b>Volume</b> (bars at the bottom of the chart) = how many shares changed hands. It shows how much conviction is behind a move.</li>
</ul>
<table><tr><th>Price</th><th>Volume</th><th>Meaning</th></tr>
<tr><td>Up</td><td>High</td><td>Strong buying (institutions?) – good</td></tr>
<tr><td>Up</td><td>Low</td><td>Weak move, may not last</td></tr>
<tr><td>Down</td><td>High</td><td>Heavy selling – warning</td></tr>
<tr><td>Down</td><td>Low</td><td>Normal pause, sellers are tired – often fine</td></tr></table>`},

{id: "trend", title: "3. Trend, support & averages", html: `
${svg(`<polyline class="p" points="20,150 80,110 120,125 190,80 230,95 300,55 340,70 420,30"/>
<text class="t" x="70" y="100">higher high</text><text class="t" x="105" y="145">higher low</text>
<line class="g" x1="20" y1="125" x2="580" y2="125"/><text class="t" x="470" y="140">support (floor)</text>
<line class="r" x1="20" y1="30" x2="580" y2="30"/><text class="t" x="470" y="22">resistance (ceiling)</text>`)}
<ul>
<li><b>Uptrend</b> = higher highs and higher lows. Only buy patterns inside an uptrend.</li>
<li><b>Support</b> = a price where buyers stepped in before. <b>Resistance</b> = where sellers stepped in.</li>
<li>When price breaks above resistance on high volume, old resistance often becomes new support.</li>
<li><b>50-day average</b> (blue line on the chart): the medium-term trend. Price above it = healthy.</li>
<li><b>200-day average</b> (orange): the long-term trend. New listings won't have it for ~10 months.</li>
<li><b>RS (relative strength)</b> in the Scanner: 1–99 rank of how the stock did vs the other scanned stocks. Leaders are usually RS 80+.</li>
</ul>`},

{id: "cup", title: "4. Cup & Handle", html: `
${svg(`<polyline class="p" points="10,150 60,40 90,70 120,110 160,135 220,140 280,132 330,100 370,50 395,72 420,80 445,68 470,62 500,25 560,10"/>
<line class="g" x1="340" y1="48" x2="590" y2="48"/><text class="t" x="520" y="62">pivot</text>
<line class="r" x1="380" y1="82" x2="590" y2="82"/><text class="t" x="530" y="96">stop</text>
<text class="t" x="40" y="30">left rim</text><text class="t" x="185" y="160">cup bottom (U)</text>
<text class="t" x="345" y="38">right rim</text><text class="t" x="395" y="100">handle</text><text class="t" x="480" y="18">breakout</text>`)}
<h4>What it means</h4>
<p>The stock rose, then fell as early buyers took profit (left side). Sellers slowly ran out, so the bottom became a calm
“U”. Price climbed back to the old high, where people who bought at the top sell to “get their money back”. That small dip is
the <b>handle</b>. When even that selling is used up, the price breaks out.</p>
<h4>Rules this scanner uses</h4>
<ul>
<li>Prior uptrend of 15%+ into the left rim (skipped for very new listings with no history).</li>
<li>Cup lasts 3 weeks to 1 year, 12–50% deep, and is <b>U-shaped, not V-shaped</b>.</li>
<li>Right rim reaches 88–105% of the left rim.</li>
<li>Handle: 1–5 weeks, 2–15% deep, stays in the <b>upper half</b> of the cup, ideally on <b>falling volume</b>.</li>
<li><b>Buy point (pivot)</b> = the right-rim high. A breakout counts on a <b>close</b> above it, best on ≥1.4× average volume.</li>
<li><b>Stop</b> = below the handle low, at most 7–8% below your buy price.</li>
</ul>
<div class="warn"><b>Common mistakes:</b> buying inside the handle too early; buying when price is already 5%+ above the pivot
(chasing); ignoring a breakout on weak volume; V-shaped “cups” after a crash.</div>
<div class="tip">Example: <a href="#" data-open="DIFFNKG" data-date="2025-07-15">Diffusion Engineers, breakout 15 July 2025</a>.</div>`},

{id: "ipo", title: "5. IPO Base", html: `
${svg(`<polyline class="p" points="10,140 50,60 70,30 95,70 130,95 170,80 210,100 250,75 290,90 330,70 370,82 410,60 440,40 470,20 540,5"/>
<line class="g" x1="60" y1="30" x2="590" y2="30"/><text class="t" x="520" y="45">base high = pivot</text>
<text class="t" x="15" y="160">listing</text><text class="t" x="180" y="130">sideways base (3+ weeks)</text><text class="t" x="450" y="60">breakout</text>`)}
<ul>
<li>After listing, a new stock usually spikes and then falls or moves sideways while IPO flippers sell.</li>
<li>Once that selling is over, a base forms. New listings have <b>no old trapped buyers</b> above, so breakouts can run fast.</li>
<li>Scanner rules: listed within 1 year, base at least 3 weeks long after the listing high, at most 50% deep.</li>
<li>“Near pivot” = within 6% of the base high. That is the time to watch it closely.</li>
<li>Better bases: shallower (under 25%), tighter in the last 2 weeks, with volume drying up.</li>
</ul>
<div class="warn">IPO stocks are also the <b>easiest to manipulate</b> (small free float, hype). Always check the risk panel.</div>`},

{id: "vcp", title: "6. VCP (Volatility Contraction)", html: `
${svg(`<polyline class="p" points="10,150 80,20 130,110 180,40 210,85 250,45 270,70 300,48 315,60 340,50 360,20 420,5"/>
<text class="t" x="90" y="130">-25%</text><text class="t" x="185" y="100">-12%</text><text class="t" x="245" y="88">-5%</text><text class="t" x="300" y="78">-3%</text>
<line class="g" x1="290" y1="48" x2="590" y2="48"/><text class="t" x="520" y="62">pivot</text>`)}
<ul>
<li>A stock in an uptrend pulls back several times, and <b>each pullback is smaller</b> than the last (for example 25% → 12% → 5%).</li>
<li>This shows sellers drying up. Volume should shrink too.</li>
<li>Scanner rules: 2+ contractions, each at most 85% of the previous, last one under 12%, price above the 50-day average.</li>
<li>Buy on the breakout above the last small contraction's high. The stop is tight (below the last low), so risk is small.</li>
</ul>`},

{id: "flag", title: "7. Bull Flag", html: `
${svg(`<polyline class="p" points="10,150 40,145 60,130 80,90 100,50 120,30 140,45 160,38 180,55 200,48 220,62 240,55 260,30 290,10"/>
<text class="t" x="20" y="100">pole +20%</text><text class="t" x="140" y="85">flag</text><text class="t" x="255" y="50">breakout</text>`)}
<ul>
<li>A sharp jump of 20%+ in 1–3 weeks (the pole), then a short, calm drift down or sideways (the flag) on lower volume.</li>
<li>The flag should give back less than half of the pole and last 1–4 weeks.</li>
<li>Flags appear often in hot new listings. They fail fast, so keep the stop tight under the flag low.</li>
</ul>`},

{id: "manip", title: "8. Spotting manipulation", html: `
<p>Small, newly listed stocks with few shares available can be moved by a handful of large accounts (“operators”).
The usual <b>pump and dump</b> goes like this:</p>
<ol><li><b>Accumulate</b> quietly at low prices.</li>
<li><b>Pump</b>: push the price up with circuit after circuit, often with tips on Telegram/WhatsApp/YouTube, “target ₹500”.</li>
<li><b>Dump</b>: sell to retail buyers who arrive late. The price collapses, often with lower circuits nobody can sell into.</li></ol>
<h4>Warning signs the risk score checks</h4>
<table><tr><th>Sign</th><th>Why it matters</th></tr>
<tr><td>On NSE <b>ASM</b> or <b>GSM</b> list</td><td>The exchange itself saw abnormal price/volume behaviour and added extra margin rules.</td></tr>
<tr><td>Traded value under ₹1–5 Cr a day</td><td>A few lakh rupees of orders can move the price.</td></tr>
<tr><td>Volume spike 7–15× normal</td><td>Sudden interest with no news is often engineered.</td></tr>
<tr><td>Upper-circuit-like days</td><td>Closing exactly at the high after a 5%+ jump, again and again.</td></tr>
<tr><td>+80–150% in 3 months</td><td>Unusual run with nothing in the results to explain it.</td></tr>
<tr><td>Extreme volatility</td><td>Huge daily swings make stop losses useless.</td></tr></table>
<h4>Also check yourself (the scanner can't)</h4>
<ul><li>Promoter holding very high (75%) or promoters pledging shares.</li>
<li>Revenue/profit not growing while the price triples.</li>
<li>Frequent preferential allotments, name changes, or “new business” announcements.</li>
<li>SME-segment stocks (bigger lot sizes, even thinner trading).</li></ul>
<div class="warn">Taking part in price rigging (circular trading, pump groups, spreading tips to move a price) is a crime under
SEBI rules, with bans and fines. Use this knowledge to <b>avoid</b> traps, not to set them.</div>`},

{id: "plan", title: "9. When to buy & when to sell", html: `
<p>Finding a pattern is only step one. You make (or lose) money with the <b>entry and exit rules</b>. For every setup the
app shows a <b>Trade plan</b> box next to the chart that follows these rules:</p>
${svg(`<polyline class="p" points="10,140 60,120 100,128 140,110 175,112 200,100 230,80 270,70 300,52 330,60 360,40 400,45 440,30 470,52 500,58 530,75"/>
<line class="g" x1="10" y1="104" x2="590" y2="104"/><text class="t" x="15" y="98">pivot = buy point</text>
<line x1="10" y1="96" x2="590" y2="96" stroke="#86efac" stroke-width="1.5" stroke-dasharray="3 3"/>
<line class="r" x1="10" y1="128" x2="590" y2="128"/><text class="t" x="15" y="145">stop loss (max −8%)</text>
<line x1="10" y1="62" x2="590" y2="62" stroke="#0891b2" stroke-width="1.5" stroke-dasharray="5 4"/><text class="t" x="15" y="57">target 1 (+20%): sell half</text>
<line x1="10" y1="30" x2="590" y2="30" stroke="#0e7490" stroke-width="1.5" stroke-dasharray="5 4"/><text class="t" x="15" y="25">target 2: sell rest</text>
<text class="t" x="208" y="122">BUY</text><text class="t" x="290" y="78">½ SOLD</text><text class="t" x="505" y="92">rest sold: closed below 20-day avg</text>`, 160)}
<h4>The action badge tells you what to do today</h4>
<table>
<tr><td><span class="act BUY_ZONE">Buy zone</span></td><td>Price has closed above the pivot and is less than 5% above it. This is the entry window. Check the volume, then buy near the close.</td></tr>
<tr><td><span class="act GET_READY">Get ready</span></td><td>Within 5% of the pivot. Set a price alert at the pivot in your broker app. Buy only after a day <b>closes</b> above it on strong volume.</td></tr>
<tr><td><span class="act WATCH">Watch</span></td><td>The pattern is forming but the price is still far below the pivot. Nothing to do yet.</td></tr>
<tr><td><span class="act EXTENDED">Extended</span></td><td>Already more than 5% above the pivot. <b>Don't chase.</b> The stop would be too far away. Wait for a pullback or the next base.</td></tr>
<tr><td><span class="act FAILED">Failed</span></td><td>Price fell back below the stop level. The setup is dead.</td></tr>
</table>
<h4>Entry rules</h4>
<ol><li>Wait for a <b>daily close</b> above the pivot, not just a quick spike during the day.</li>
<li>Volume that day should be at least <b>1.4× normal</b> (the plan shows the exact number of shares).</li>
<li>Buy only inside the buy zone: pivot to pivot + 5%.</li>
<li>Check the market banner at the top of the Scanner. In a market pullback or downtrend, use half size or skip the trade.</li>
<li>Size the position with the 1% rule. The plan box calculates the number of shares for your capital.</li></ol>
<h4>Exit rules (decide them BEFORE you buy)</h4>
<ol><li><b>Stop loss:</b> below the pattern low, never more than 8% under your buy price. Place it as an order the same day.</li>
<li><b>Target 1 (+20%):</b> sell half. Move the stop on the rest up to your buy price, so the trade can no longer lose money.</li>
<li><b>Let the rest run:</b> hold while the price closes above its 20-day average. Sell on the first close below it, or at target 2.</li>
<li><b>Time stop:</b> after 40 trading days, if it's up less than 5%, sell. Use the money for a better setup.</li></ol>
<h4>Then track it in “My Trades”</h4>
<p>Press <b>I bought this</b> in the plan box (or <b>+ Add a trade</b>). Every day the
<a href="#" data-view="trades">My Trades</a> tab checks each position against these rules and shows a badge:
<span class="act HOLD">Hold</span> <span class="act BOOK_HALF">Book half</span> <span class="act EXIT">Exit now</span>
<span class="act TIME_EXIT">Time stop</span>. Click <b>Refresh prices</b> there after 4 pm.</p>
<div class="warn">Be honest about the numbers: the Backtest tab shows these rules give a <b>small</b> edge on past data.
The plan mainly protects you from big losses. It does not guarantee profits.</div>`},

{id: "riskmgmt", title: "10. Risk management", html: `
<p>The Backtest tab shows something important: <b>most breakouts fail</b> (roughly 1 in 3 works). Traders still make money because
winners are much bigger than losers. That only works if you <b>cut losses quickly</b>.</p>
<h4>The 1% rule (position size)</h4>
<p>Never lose more than 1% of your capital on one trade.</p>
<table><tr><td>Capital</td><td>₹1,00,000</td></tr><tr><td>Max loss per trade (1%)</td><td>₹1,000</td></tr>
<tr><td>Buy at pivot</td><td>₹335</td></tr><tr><td>Stop loss</td><td>₹310 (risk ₹25 per share)</td></tr>
<tr><td><b>Shares to buy</b></td><td><b>₹1,000 ÷ ₹25 = 40 shares</b> (₹13,400)</td></tr></table>
<ul><li>Put the stop loss order in the moment you buy. Never move it lower.</li>
<li>Don't buy more than ~5% above the pivot. Chasing ruins the risk/reward.</li>
<li>Book part of the profit at +20–25%, then trail the stop under the 10/20-day average.</li>
<li>When the overall market (Nifty) is in a downtrend, most breakouts fail. Trade less, or not at all.</li></ul>`},

{id: "checklist", title: "11. Checklist before buying", html: `
<ol>
<li>Pattern status is <b>Breakout</b> today or <b>Near pivot</b> (and you'll buy only above the pivot).</li>
<li>Breakout volume ≥ 1.4× average.</li>
<li>Price is above the 50-day average. RS 70+.</li>
<li>Risk score <b>Low</b> (or Medium, if you know why). Not on ASM/GSM.</li>
<li>Liquidity ≥ ₹5 Cr per day, so you can get out.</li>
<li>Stop loss is within 8% of entry. Position sized with the 1% rule.</li>
<li>Nifty is not in a downtrend.</li>
<li>Results are growing: check the latest quarterly sales and profit.</li>
<li>Decision check is not <b>Wait</b> or <b>Avoid</b>: no 90-day anchor unlock in the next 2 weeks (see sections 14 and 17).</li>
<li>You wrote down entry, stop and target in your journal <i>before</i> buying.</li>
</ol>`},

{id: "glossary", title: "12. Glossary", html: `
<table>
<tr><td><b>Pivot / buy point</b></td><td>The price that, when crossed, completes the pattern.</td></tr>
<tr><td><b>Breakout</b></td><td>A close above the pivot.</td></tr>
<tr><td><b>Base</b></td><td>Any sideways/consolidation period before a move.</td></tr>
<tr><td><b>Overhead supply</b></td><td>People who bought higher and want to sell when they are back to even.</td></tr>
<tr><td><b>Circuit</b></td><td>The exchange's daily price limit (2/5/10/20%). Upper circuit = only buyers left.</td></tr>
<tr><td><b>Free float</b></td><td>Shares not held by promoters, i.e. the ones that actually trade.</td></tr>
<tr><td><b>ASM / GSM</b></td><td>NSE/BSE surveillance lists for stocks with abnormal moves or weak fundamentals.</td></tr>
<tr><td><b>Win rate</b></td><td>The share of trades that made money.</td></tr>
<tr><td><b>Expectancy</b></td><td>The average result per trade, with winners and losers combined.</td></tr>
<tr><td><b>Paper trading</b></td><td>Practising on paper with no real money.</td></tr>
</table>`},

{id: "ipo101", title: "13. IPO basics: price, subscription, anchors", html: `
<p>Every new listing starts with an <b>IPO</b> (initial public offer): the company and its early owners sell shares to the public at a fixed
<b>issue price</b>. These numbers are known <i>before</i> the stock trades, so they are fair to use in decisions (and in the backtest).</p>
${svg(`<line x1="30" y1="80" x2="570" y2="80" stroke="#9ca3af" stroke-width="2"/>
<g class="t"><circle cx="60" cy="80" r="6" fill="#d97706"/><text x="20" y="60">Anchor day</text><text x="20" y="110">big funds buy first</text>
<circle cx="170" cy="80" r="6" fill="#4f46e5"/><text x="135" y="60">IPO open</text>
<circle cx="260" cy="80" r="6" fill="#4f46e5"/><text x="228" y="60">IPO close</text><text x="200" y="110">subscription known</text>
<circle cx="370" cy="80" r="6" fill="#4f46e5"/><text x="340" y="60">Allotment</text><text x="320" y="110">lock-in clocks start</text>
<circle cx="480" cy="80" r="6" fill="#16a34a"/><text x="455" y="60">Listing</text><text x="440" y="110">first trade</text></g>`, 130)}
<h4>The numbers in the "IPO details" dropdown</h4>
<table>
<tr><td><b>Issue price / price band</b></td><td>What IPO buyers paid (e.g. ₹140, band ₹133–140). The most important line on the chart: above it, every IPO holder is in profit.</td></tr>
<tr><td><b>Listing gain</b></td><td>First trade vs issue price. ₹165 open on a ₹140 IPO = +18%.</td></tr>
<tr><td><b>Subscription (x times)</b></td><td>How many shares were bid for, divided by shares on offer. 41x = demand was 41 times the supply.</td></tr>
<tr><td><b>QIB</b></td><td>Qualified institutional buyers: mutual funds, insurers, foreign funds. They do research. (The app shows bids placed
through NSE only, which can be lower than the final NSE + BSE figure in the news. In our backtest this number did <b>not</b> predict
which breakouts worked.)</td></tr>
<tr><td><b>NII / HNI</b></td><td>Rich individuals and companies (bids above ₹2 lakh). Often borrow money to apply, so they sell fast on listing.</td></tr>
<tr><td><b>Retail</b></td><td>Small investors (up to ₹2 lakh). Very high retail with low QIB = excitement without smart money.</td></tr>
<tr><td><b>Anchor book</b></td><td>Big funds that buy one working day <i>before</i> the IPO opens, at the issue price. They can't sell for 30/90 days.</td></tr>
<tr><td><b>Fresh issue vs OFS</b></td><td>Fresh = new money goes to the company. Offer for sale (OFS) = existing owners cashing out. More OFS = owners selling.</td></tr>
</table>
<div class="tip">Example: open <a href="#" data-open="MILKYMIST">Milky Mist</a> and click <b>IPO details &amp; lock-in calendar</b> under the chart.
QIB 111x, anchors ₹465 Cr, listed +18%, now more than double the IPO price.</div>`},

{id: "lockin", title: "14. Lock-ins: when big holders can sell", html: `
<p>Some holders are <b>not allowed to sell</b> for a while after listing. The day a lock-in ends, a lot of shares suddenly <i>can</i>
be sold. That extra supply often pushes the price down for a few days. This is called an <b>unlock</b>.</p>
<table>
<tr><th>Who</th><th>Locked for</th><th>Do they usually sell?</th></tr>
<tr><td>Anchor investors (half)</td><td>30 days from allotment</td><td>Often, if they have a quick profit</td></tr>
<tr><td>Anchor investors (other half)</td><td>90 days</td><td>Often</td></tr>
<tr><td>Pre-IPO investors (private equity, early backers)</td><td>6 months</td><td><b>Yes, this is the big one.</b> They have waited years to exit</td></tr>
<tr><td>Promoter shares above 20%</td><td>6 months</td><td>Rarely</td></tr>
<tr><td>Promoter minimum 20%</td><td>18 months (3 years for big project money)</td><td>Rarely</td></tr>
</table>
<p class="muted">Dates in the app are counted from the allotment date (about 2 working days before listing) and are approximate.
The exact dates are in the company's lock-in notice on the NSE/BSE website.</p>
<h4>How big is an unlock? "Days of volume"</h4>
<p>The app divides the unlocked shares by the stock's normal daily volume (20-day average). Milky Mist's 6-month unlock is about
5.6% of the company = <b>34 days of normal trading</b>. If even a third of that is sold, it is weeks of extra supply. An unlock of 2 days of
volume hardly matters; 30+ days matters a lot.</p>
<h4>How to use it</h4>
<ol>
<li><b>Don't buy fresh in the 2 weeks before the 90-day anchor unlock.</b> The decision check shows <span class="lvl Wait">Wait</span>.
The backtest found this is the unlock that hurts; the 30-day and 6-month unlocks did not hurt on average (see the table below).</li>
<li><b>After the unlock, watch the price for 10 days.</b> If it holds (or rises), the new supply was absorbed by strong buyers: a good sign.
The app marks this as <b>✓ Price held up after the last unlock</b>.</li>
<li>If the price falls hard after the unlock, the early investors are leaving. Let it build a new base first.</li>
<li>Orange squares on the chart show past unlock dates, so you can see how the stock reacted.</li>
</ol>
<div id="learnUnlock"></div>`},

{id: "early", title: "15. Catching the first run after listing", html: `
<p>An IPO base needs at least 3 weeks of sideways trading, so it misses the very first run (like Milky Mist going from ₹200 to ₹350 in the
first two months). Three extra setups look for that early move:</p>
${svg(`<polyline class="p" points="20,120 50,70 80,95 110,60 140,100 170,110 200,95 230,85 260,75 290,52 320,40 360,30"/>
<line class="g" x1="20" y1="60" x2="380" y2="60"/><text class="t" x="390" y="64">first-3-day high = pivot</text>
<circle cx="290" cy="52" r="7" fill="none" stroke="#16a34a" stroke-width="2"/><text class="t" x="250" y="20">first close above it = buy</text>
<text class="t" x="30" y="150">day 1</text><text class="t" x="100" y="150">day 3</text><text class="t" x="270" y="150">day 7</text>`, 160)}
<h4>1. First-week high breakout</h4>
<ul><li><b>Pivot</b> = the highest price of the first 3 trading days.</li>
<li><b>Buy</b> when a day <b>closes</b> above it, within the first 40 trading days.</li>
<li><b>Volume</b> is compared with the average since listing (leaving out the listing day, which always has huge volume).</li>
<li><b>Stop</b> = lowest point after listing, but never more than 8% below your buy.</li>
<li>Why it works: the listing-day sellers (people who got shares and flip them) are done. A new high means fresh buyers are in charge.</li></ul>
<div class="tip">Milky Mist: first-3-day high ₹211.80; first close above it on <a href="#" data-open="MILKYMIST" data-date="2026-08-26">26 Aug 2026</a> at ₹222.
The 8% stop was never touched and the stock went above ₹330.</div>
<h4>2. Issue-price reclaim</h4>
<ul><li>The stock fell <b>below its IPO price</b> and closed there for at least 5 days. Everyone who got shares is losing.</li>
<li><b>Buy</b> on the first close back <b>above the IPO price</b>. The people who wanted out "at break-even" have sold.</li>
<li>Stop below the low it made under the IPO price (max 8%).</li></ul>
<h4>3. Listing-day high</h4>
<ul><li><b>Pivot</b> = the highest price of the listing day itself.</li>
<li><b>Buy</b> on the first close above it, within the first 10 trading days. Stop: lowest point so far, max 8% below your buy.</li>
<li>I first added this as a <i>test only</i>, expecting day-1 chaos to make it fail. The backtest said the opposite: it was the
<b>best early setup</b>, so it is now shown as a signal. That is how every rule here should be treated: test it, then believe the numbers.</li></ul>
<div class="tip"><b>The most important finding:</b> these early setups work on <b>real NSE IPOs</b> and not on other "new listings"
(stocks moved up from the SME platform, demergers, direct listings). On real IPOs the first-week and listing-day breakouts averaged
about +6% to +7% per trade and won about half the time, in both halves of the test period. On the other listings they averaged about zero.
Real IPOs have fresh IPO buyers, anchors and a known IPO price; migrated stocks have years of old holders waiting to sell.
The <b>IPO details</b> dropdown tells you which kind you are looking at ("not an NSE IPO").</div>
<div id="learnEarly"></div>`},

{id: "company", title: "16. Reading the company panel", html: `
<p>Open <b>About the company</b> under any chart. You don't need to be an accountant: six numbers tell most of the story.</p>
<table>
<tr><td><b>Sales growth</b></td><td>Is the business getting bigger? 20%+ a year is fast. Fast growth is what the market pays up for.</td></tr>
<tr><td><b>Profit / loss</b></td><td>A loss-making company moves on hope, not earnings. Smaller size, faster exit.</td></tr>
<tr><td><b>Quarterly profit trend</b></td><td>Rising bars = the business has momentum. Two falling quarters in a row is a warning.</td></tr>
<tr><td><b>P/E</b></td><td>Price ÷ yearly profit per share. P/E 99 = you pay ₹99 for each ₹1 of yearly profit. High P/E is fine if growth is fast, but
the stock falls hard on any disappointment.</td></tr>
<tr><td><b>Debt / equity</b></td><td>Debt compared with shareholders' money. Above 1x is high; interest costs can eat profits.</td></tr>
<tr><td><b>Promoter holding</b></td><td>How much the founders own. High (50%+) = skin in the game. Watch it every quarter: a falling % means promoters are selling.</td></tr>
</table>
<div class="tip">These are <b>today's</b> numbers. We can't honestly test them on old trades (we don't have what they were back then),
so in the decision check they count only ±1 point and are marked "(not tested)". Use them to avoid bad businesses,
not to time entries.</div>`},

{id: "decide", title: "17. The decision check: putting it together", html: `
<p>The chart tells you <b>when</b> (buy zone, stop, targets). The <b>decision check</b> in the Trade plan box tells you
<b>how much to trust it</b>, and so <b>how many shares</b> to buy. It never changes the chart signal.</p>
<h4>How the score is built: only what the backtest proved gets points</h4>
<p>I first planned points for QIB demand, listing gain and price vs IPO price, because they <i>sound</i> right. The backtest showed
they did <b>not</b> separate winners from losers, so they are now shown for information with 0 points. Using your brain means
letting the numbers overrule a good story.</p>
<table>
<tr><th>Fact</th><th>Points</th><th>Evidence</th></tr>
<tr><td>This setup's own track record (≥ +2% per trade / below 0%)</td><td>+1 / −1</td><td>Tested. E.g. IPO base on a real IPO vs on an SME move or demerger</td></tr>
<tr><td>90-day anchor unlock in the next 14 days</td><td>→ Wait</td><td>Tested. Most stocks fell vs the Nifty after it</td></tr>
<tr><td>30-day anchor / 6-month unlock soon</td><td>0 (note)</td><td>Tested. No average damage</td></tr>
<tr><td>Price held / fell after the last unlock</td><td>+1 / −1</td><td>Logic, not tested</td></tr>
<tr><td>Profit / loss last year · high debt</td><td>+1 / −1 · −1</td><td>Business quality, not testable</td></tr>
<tr><td>QIB demand, listing gain, price vs IPO price</td><td>0 (info)</td><td>Tested. No consistent edge</td></tr>
</table>
<h4>Level → position size</h4>
<table>
<tr><td><span class="lvl High">High</span></td><td>score ≥ 2 <b>and</b> a good tested track record</td><td>100% of the normal size from the 1% risk rule</td></tr>
<tr><td><span class="lvl Normal">Normal</span></td><td>0 or 1</td><td>75%</td></tr>
<tr><td><span class="lvl Low">Low</span></td><td>−1 or −2</td><td>50%</td></tr>
<tr><td><span class="lvl Wait">Wait</span></td><td>90-day anchor unlock soon</td><td>0: wait until about 10 trading days after it, then look again</td></tr>
<tr><td><span class="lvl Avoid">Avoid</span></td><td>−3 or less</td><td>0: skip it</td></tr>
</table>
<p>The Scanner table has an <b>Edge</b> column, so you can sort the day's setups by it.</p>
<div id="learnDecide"></div>
<h4>Your updated routine</h4>
<ol><li>Scanner → pick setups in <b>Buy zone</b> / <b>Get ready</b>.</li>
<li>Sort by <b>Edge</b>. Start with High, then Normal.</li>
<li>Open the chart → read the plan → read the decision check → buy the <b>suggested</b> number of shares.</li>
<li>Open <b>IPO details</b>: note the next unlock date in your journal. If your trade isn't in profit by then, tighten the stop.</li>
<li>Open <b>About the company</b> once: skip loss-makers with high debt.</li></ol>`},
{id: "strategies", title: "18. Strategies 1, 2 and 3", html: `
<p>Two complete rule sets built from everything above. Each has its own tab with the rules step by step, today's plan and a ₹1,00,000 account test.</p>
<table>
<tr><th></th><th>Strategy 1 · IPO Launchpad</th><th>Strategy 2 · Safe Harvest</th></tr>
<tr><td>Buys</td><td colspan="2">A real NSE IPO closing above its listing-day high or first-week high</td></tr>
<tr><td>Extra filters</td><td>₹5 Cr/day traded, risk Low/Medium, market not in a downtrend</td><td>₹5 Cr/day, risk Low, Nifty above its 50-day average, max 3% above the buy point</td></tr>
<tr><td>Sell half at</td><td>+20%</td><td>+5%</td></tr>
<tr><td>Result in the test</td><td>about half the trades win, but wins are 2× losses → account doubled</td><td>about 7 in 10 trades end in profit, small wins → slow, steady growth</td></tr>
</table>
<p><b>Why not 90%?</b> A high win rate always has a price: you book profits early, so each win is small. Pushing the win rate past
about 75% made the average trade worse, or only worked on past data (curve-fitting). Strategy 2 was tuned on 2025–2026 and then
checked once on 2022–2024, which it had never seen. It held up there (73%).</p>
<p><b>Strategy 3 · Launchpad Pro</b> is Strategy 1 with two extra checks: the Nifty must be above its 50-day average, and the stock must be
above its IPO price. About 40 variations were tested; these two checks were the ones that improved both 2022–2024 and 2025–2026:
55% of trades won, +5.0% per trade, with a smaller worst fall.</p>
<p>Pick one strategy and follow all of its rules. Paper-trade it first.</p>`},
];
