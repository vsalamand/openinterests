"""THE CONNECT WINDOW AND THE WALLET'S WATCH — plan A5 (wallet connection), lot L2, variant (a) `wagmi`; beta Mainnet
mandate rev. 3 §4.2, §5; mockups UX-B1 v3 02b (Connect) and 02c (no wallet).

One file, `oi-wallet.js`, public, loaded on demand by `oi.js` (`ui.LIVE_JS`): at a visitor's first « Connect », and on
every page of a session (the wallet is listened to). Its head is the wagmi library built once and committed
(`vendor/wagmi.js`, `scripts/wallet/build.sh`); its tail is this module's script:

- **Connect** — our dialog (`.psheet`): the wallets the browser announces (EIP-6963), else « Browser wallet » for a lone
  `window.ethereum`, else the three « Install ↗ ». A wallet chosen: connect (its account prompt), the wallet's chain if
  the sign-in accepts it — else a switch to Ethereum asked —; THIS BROWSER'S SESSION PAUSED for that address and chain
  resumed, no signature (`resume`, Vincent 2026-11-19: « un sign out sur Hyperliquid ne conduit pas à une nouvelle
  signature lors de la reconnexion suivante ») — else the server's EIP-4361 message signed (`personal_sign`), the
  server verifies and opens the session; the same address is loaded again. Refused (4001): the row comes back, nothing
  said; any other failure: « Not signed in ».
- **The watch**, on a page of a session: another account, another chain, the wallet's disconnect, the wallet retained
  gone — the page is masked at once, then the session paused (`signout` with the address the page showed, its answer
  awaited under the mask; a failure stays masked, never reloads), then the same address loaded again. A locked wallet
  (no account, the site's permission kept) stays masked and inert until the same address comes back, without a new
  signature — when the wallet says it is locked: MetaMask's lock is invisible to the site (trial of 2026-11-17: its
  account still returned, no event), the page stays as it is and any signature asks the wallet's password.
- **Sign out**, the account menu's row and Settings': the same ordered pause, then the Home (the default page, Vincent
  2026-12-02) — never the page again, an account's page opening Connect by itself for a visitor (scene S-A,
  2026-11-19). **« Disable trading »**, Settings' row (trading plan, lot L6): the agent replaced by the main wallet, this browser's key erased, then the session CLOSED
  (`close`): the next connection signs.
- **The session in the browser** (lot L3): told by another tab that a session opened or closed (`BroadcastChannel`), or
  restored from the browser's cache, a page is masked and asks the session — another account's, or none: reloaded.
  Only the page on top listens; a frame of ours is masked with it. At a page's start, the wallet's chain is compared
  with the session's. Each press says the account its page was drawn for (`ui.LIVE_JS`): the server refuses another's.

Nothing of an address is written in the browser's storage: only the wallet's id (`oi.wallet`, its EIP-6963 rdns)."""
from __future__ import annotations

import functools
import json
from pathlib import Path

FILE = "oi-wallet.js"
VENDOR = Path(__file__).with_name("vendor") / "wagmi.js"

#: THE THREE WALLETS' OWN ICONS, before « Install » (framing 107, group 3): data from the MIT package
#: @rainbow-me/rainbowkit 2.1.6, drawn as an <img>, never as markup
ICONS = {
    "Rabby": (
        "data:image/svg+xml,%3Csvg%20xmlns=%22http://www.w3.org/2000/svg%22%20fill=%22none%22%20viewBox=%220%200%2028%2"
        "028%22%3E%3Cg%20clip-path=%22url(%23a)%22%3E%3Cpath%20fill=%22%238697FF%22%20d=%22M28%200H0v28h28V0Z%22/%3E%3C"
        "path%20fill=%22url(%23b)%22%20d=%22M22.54%2015.078c.677-1.514-2.673-5.744-5.874-7.506-2.017-1.365-4.12-1.178-4"
        ".545-.579-.935%201.316%203.094%202.43%205.788%203.731-.58.252-1.125.703-1.446%201.28-1.004-1.096-3.209-2.04-5."
        "796-1.28-1.743.513-3.191%201.721-3.751%203.546a1.097%201.097%200%201%200-.445%202.1c.112%200%20.463-.075.463-."
        "075l5.612.041c-2.244%203.56-4.018%204.081-4.018%204.698s1.697.45%202.335.22c3.05-1.1%206.327-4.531%206.89-5.51"
        "9%202.36.295%204.345.33%204.786-.657Z%22/%3E%3Cpath%20fill=%22url(%23c)%22%20fill-rule=%22evenodd%22%20d=%22m1"
        "7.885%2010.713.025.01c.125-.049.105-.233.07-.378-.078-.333-1.438-1.676-2.715-2.277-1.743-.82-3.025-.777-3.212-"
        ".398.356.726%201.998%201.408%203.714%202.12.723.3%201.46.606%202.118.923Z%22%20clip-rule=%22evenodd%22/%3E%3Cp"
        "ath%20fill=%22url(%23d)%22%20fill-rule=%22evenodd%22%20d=%22M15.701%2018.036a10.296%2010.296%200%200%200-1.2-."
        "37c.482-.862.583-2.138.128-2.945-.639-1.133-1.44-1.736-3.304-1.736-1.024%200-3.783.346-3.832%202.648-.005.242%"
        "200%20.464.017.667l5.036.037a17.264%2017.264%200%200%201-1.871%202.483c.669.172%201.221.316%201.728.448.48.125"
        ".92.24%201.38.357a21.003%2021.003%200%200%200%201.918-1.59Z%22%20clip-rule=%22evenodd%22/%3E%3Cpath%20fill=%22"
        "url(%23e)%22%20d=%22M6.848%2016.063c.206%201.75%201.2%202.435%203.232%202.638%202.032.203%203.197.067%204.749."
        "208%201.296.118%202.453.778%202.882.55.386-.205.17-.947-.347-1.423-.67-.617-1.597-1.046-3.229-1.199.325-.89.23"
        "4-2.138-.27-2.817-.731-.982-2.079-1.426-3.785-1.232-1.782.202-3.49%201.08-3.232%203.275Z%22/%3E%3C/g%3E%3Cdefs"
        "%3E%3ClinearGradient%20id=%22b%22%20x1=%2210.464%22%20x2=%2222.394%22%20y1=%2213.737%22%20y2=%2217.12%22%20gra"
        "dientUnits=%22userSpaceOnUse%22%3E%3Cstop%20stop-color=%22%23fff%22/%3E%3Cstop%20offset=%221%22%20stop-color=%"
        "22%23fff%22/%3E%3C/linearGradient%3E%3ClinearGradient%20id=%22c%22%20x1=%2220.386%22%20x2=%2211.779%22%20y1=%2"
        "213.509%22%20y2=%224.879%22%20gradientUnits=%22userSpaceOnUse%22%3E%3Cstop%20stop-color=%22%237258DC%22/%3E%3C"
        "stop%20offset=%221%22%20stop-color=%22%23797DEA%22%20stop-opacity=%220%22/%3E%3C/linearGradient%3E%3ClinearGra"
        "dient%20id=%22d%22%20x1=%2215.94%22%20x2=%227.673%22%20y1=%2218.337%22%20y2=%2213.584%22%20gradientUnits=%22us"
        "erSpaceOnUse%22%3E%3Cstop%20stop-color=%22%237461EA%22/%3E%3Cstop%20offset=%221%22%20stop-color=%22%23BFC2FF%2"
        "2%20stop-opacity=%220%22/%3E%3C/linearGradient%3E%3ClinearGradient%20id=%22e%22%20x1=%2211.177%22%20x2=%2216.7"
        "65%22%20y1=%2213.648%22%20y2=%2220.749%22%20gradientUnits=%22userSpaceOnUse%22%3E%3Cstop%20stop-color=%22%23ff"
        "f%22/%3E%3Cstop%20offset=%22.984%22%20stop-color=%22%23D5CEFF%22/%3E%3C/linearGradient%3E%3CclipPath%20id=%22a"
        "%22%3E%3Cpath%20fill=%22%23fff%22%20d=%22M0%200h28v28H0z%22/%3E%3C/clipPath%3E%3C/defs%3E%3C/svg%3E"),
    "MetaMask": (
        "data:image/svg+xml,%3Csvg%20width=%2228%22%20height=%2228%22%20viewBox=%220%200%2028%2028%22%20fill=%22none%22"
        "%20xmlns=%22http://www.w3.org/2000/svg%22%3E%0A%3Crect%20width=%2228%22%20height=%2228%22%20fill=%22white%22/%"
        "3E%0A%3Cpath%20d=%22M24.0891%203.1199L15.3446%209.61456L16.9617%205.7828L24.0891%203.1199Z%22%20fill=%22%23E27"
        "61B%22%20stroke=%22%23E2761B%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin="
        "%22round%22/%3E%0A%3Cpath%20d=%22M3.90207%203.1199L12.5763%209.67608L11.0383%205.7828L3.90207%203.1199Z%22%20f"
        "ill=%22%23E4761B%22%20stroke=%22%23E4761B%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20str"
        "oke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M20.9429%2018.1745L18.6139%2021.7426L23.597%2023.1136L25.0295%20"
        "18.2536L20.9429%2018.1745Z%22%20fill=%22%23E4761B%22%20stroke=%22%23E4761B%22%20stroke-width=%220.0878845%22%2"
        "0stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M2.97929%2018.2536L4.40301%2023"
        ".1136L9.38607%2021.7426L7.05713%2018.1745L2.97929%2018.2536Z%22%20fill=%22%23E4761B%22%20stroke=%22%23E4761B%2"
        "2%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d="
        "%22M9.10483%2012.1456L7.71626%2014.2461L12.6642%2014.4658L12.4884%209.14877L9.10483%2012.1456Z%22%20fill=%22%2"
        "3E4761B%22%20stroke=%22%23E4761B%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linej"
        "oin=%22round%22/%3E%0A%3Cpath%20d=%22M18.8864%2012.1456L15.4589%209.08725L15.3446%2014.4658L20.2837%2014.2461L"
        "18.8864%2012.1456Z%22%20fill=%22%23E4761B%22%20stroke=%22%23E4761B%22%20stroke-width=%220.0878845%22%20stroke-"
        "linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M9.38606%2021.7426L12.3566%2020.2925L9."
        "79033%2018.2888L9.38606%2021.7426Z%22%20fill=%22%23E4761B%22%20stroke=%22%23E4761B%22%20stroke-width=%220.0878"
        "845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M15.6347%2020.2925L18.6"
        "139%2021.7426L18.2009%2018.2888L15.6347%2020.2925Z%22%20fill=%22%23E4761B%22%20stroke=%22%23E4761B%22%20stroke"
        "-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M18.613"
        "9%2021.7426L15.6347%2020.2925L15.8719%2022.2348L15.8456%2023.0521L18.6139%2021.7426Z%22%20fill=%22%23D7C1B3%22"
        "%20stroke=%22%23D7C1B3%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22rou"
        "nd%22/%3E%0A%3Cpath%20d=%22M9.38606%2021.7426L12.1544%2023.0521L12.1368%2022.2348L12.3566%2020.2925L9.38606%20"
        "21.7426Z%22%20fill=%22%23D7C1B3%22%20stroke=%22%23D7C1B3%22%20stroke-width=%220.0878845%22%20stroke-linecap=%2"
        "2round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M12.1984%2017.0056L9.72002%2016.2762L11.4689%2015"
        ".4765L12.1984%2017.0056Z%22%20fill=%22%23233447%22%20stroke=%22%23233447%22%20stroke-width=%220.0878845%22%20s"
        "troke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M15.7928%2017.0056L16.5223%2015.4"
        "765L18.28%2016.2762L15.7928%2017.0056Z%22%20fill=%22%23233447%22%20stroke=%22%23233447%22%20stroke-width=%220."
        "0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M9.38606%2021.7426L"
        "9.80791%2018.1745L7.05712%2018.2536L9.38606%2021.7426Z%22%20fill=%22%23CD6116%22%20stroke=%22%23CD6116%22%20st"
        "roke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M18"
        ".1921%2018.1745L18.6139%2021.7426L20.9429%2018.2536L18.1921%2018.1745Z%22%20fill=%22%23CD6116%22%20stroke=%22%"
        "23CD6116%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3"
        "Cpath%20d=%22M20.2837%2014.2461L15.3446%2014.4658L15.8016%2017.0057L16.5311%2015.4765L18.2888%2016.2762L20.283"
        "7%2014.2461Z%22%20fill=%22%23CD6116%22%20stroke=%22%23CD6116%22%20stroke-width=%220.0878845%22%20stroke-lineca"
        "p=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M9.72002%2016.2762L11.4777%2015.4765L12.1984%"
        "2017.0057L12.6642%2014.4658L7.71626%2014.2461L9.72002%2016.2762Z%22%20fill=%22%23CD6116%22%20stroke=%22%23CD61"
        "16%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%"
        "20d=%22M7.71626%2014.2461L9.79033%2018.2888L9.72002%2016.2762L7.71626%2014.2461Z%22%20fill=%22%23E4751F%22%20s"
        "troke=%22%23E4751F%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%2"
        "2/%3E%0A%3Cpath%20d=%22M18.2888%2016.2762L18.2009%2018.2888L20.2837%2014.2461L18.2888%2016.2762Z%22%20fill=%22"
        "%23E4751F%22%20stroke=%22%23E4751F%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-lin"
        "ejoin=%22round%22/%3E%0A%3Cpath%20d=%22M12.6642%2014.4658L12.1984%2017.0057L12.7784%2020.0025L12.9102%2016.056"
        "5L12.6642%2014.4658Z%22%20fill=%22%23E4751F%22%20stroke=%22%23E4751F%22%20stroke-width=%220.0878845%22%20strok"
        "e-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M15.3446%2014.4658L15.1073%2016.0477L"
        "15.2128%2020.0025L15.8016%2017.0057L15.3446%2014.4658Z%22%20fill=%22%23E4751F%22%20stroke=%22%23E4751F%22%20st"
        "roke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M15"
        ".8016%2017.0056L15.2128%2020.0025L15.6347%2020.2925L18.2009%2018.2888L18.2888%2016.2762L15.8016%2017.0056Z%22%"
        "20fill=%22%23F6851B%22%20stroke=%22%23F6851B%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20"
        "stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M9.72002%2016.2762L9.79033%2018.2888L12.3566%2020.2925L12.778"
        "4%2020.0025L12.1984%2017.0056L9.72002%2016.2762Z%22%20fill=%22%23F6851B%22%20stroke=%22%23F6851B%22%20stroke-w"
        "idth=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M15.8456%"
        "2023.0521L15.8719%2022.2348L15.6522%2022.0414H12.339L12.1368%2022.2348L12.1544%2023.0521L9.38606%2021.7426L10."
        "3528%2022.5336L12.3126%2023.8958H15.6786L17.6472%2022.5336L18.6139%2021.7426L15.8456%2023.0521Z%22%20fill=%22%"
        "23C0AD9E%22%20stroke=%22%23C0AD9E%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-line"
        "join=%22round%22/%3E%0A%3Cpath%20d=%22M15.6347%2020.2925L15.2128%2020.0025H12.7784L12.3566%2020.2925L12.1368%2"
        "022.2348L12.339%2022.0414H15.6522L15.8719%2022.2348L15.6347%2020.2925Z%22%20fill=%22%23161616%22%20stroke=%22%"
        "23161616%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3"
        "Cpath%20d=%22M24.4583%2010.0364L25.2053%206.45072L24.0891%203.1199L15.6347%209.39485L18.8864%2012.1456L23.4827"
        "%2013.4903L24.5022%2012.3038L24.0628%2011.9874L24.7658%2011.3459L24.221%2010.924L24.924%2010.3879L24.4583%2010"
        ".0364Z%22%20fill=%22%23763D16%22%20stroke=%22%23763D16%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22r"
        "ound%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M2.79472%206.45072L3.54174%2010.0364L3.06717%2010.3"
        "879L3.77024%2010.924L3.23415%2011.3459L3.93722%2011.9874L3.4978%2012.3038L4.50847%2013.4903L9.10483%2012.1456L"
        "12.3566%209.39485L3.90207%203.1199L2.79472%206.45072Z%22%20fill=%22%23763D16%22%20stroke=%22%23763D16%22%20str"
        "oke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M23."
        "4827%2013.4903L18.8864%2012.1456L20.2837%2014.2461L18.2009%2018.2888L20.9429%2018.2536H25.0295L23.4827%2013.49"
        "03Z%22%20fill=%22%23F6851B%22%20stroke=%22%23F6851B%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22roun"
        "d%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%20d=%22M9.10484%2012.1456L4.50848%2013.4903L2.97929%2018.2536"
        "H7.05713L9.79033%2018.2888L7.71626%2014.2461L9.10484%2012.1456Z%22%20fill=%22%23F6851B%22%20stroke=%22%23F6851"
        "B%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%0A%3Cpath%2"
        "0d=%22M15.3446%2014.4658L15.6347%209.39485L16.9705%205.7828H11.0383L12.3566%209.39485L12.6642%2014.4658L12.769"
        "6%2016.0653L12.7784%2020.0025H15.2128L15.2304%2016.0653L15.3446%2014.4658Z%22%20fill=%22%23F6851B%22%20stroke="
        "%22%23F6851B%22%20stroke-width=%220.0878845%22%20stroke-linecap=%22round%22%20stroke-linejoin=%22round%22/%3E%"
        "0A%3C/svg%3E%0A"),
    "Phantom": (
        "data:image/svg+xml,%3Csvg%20xmlns=%22http://www.w3.org/2000/svg%22%20width=%2228%22%20height=%2228%22%20fill=%"
        "22none%22%3E%3Cg%20clip-path=%22url(%23a)%22%3E%3Cpath%20fill=%22%23AB9FF2%22%20d=%22M28%200H0v28h28V0Z%22/%3E"
        "%3Cpath%20fill=%22%23FFFDF8%22%20fill-rule=%22evenodd%22%20d=%22M12.063%2018.128c-1.173%201.796-3.137%204.07-5"
        ".75%204.07-1.236%200-2.424-.51-2.424-2.719%200-5.627%207.682-14.337%2014.81-14.337%204.056%200%205.671%202.813"
        "%205.671%206.008%200%204.101-2.66%208.79-5.306%208.79-.84%200-1.252-.46-1.252-1.192%200-.19.032-.397.095-.62-."
        "902%201.542-2.645%202.973-4.276%202.973-1.188%200-1.79-.747-1.79-1.797%200-.381.079-.778.222-1.176Zm9.63-7.089"
        "c0%20.931-.549%201.397-1.163%201.397-.624%200-1.164-.466-1.164-1.397%200-.93.54-1.396%201.164-1.396.614%200%20"
        "1.164.465%201.164%201.396Zm-3.49%200c0%20.931-.55%201.397-1.164%201.397-.624%200-1.164-.466-1.164-1.397%200-.9"
        "3.54-1.396%201.164-1.396.614%200%201.164.465%201.164%201.396Z%22%20clip-rule=%22evenodd%22/%3E%3C/g%3E%3Cdefs%"
        "3E%3CclipPath%20id=%22a%22%3E%3Cpath%20fill=%22%23fff%22%20d=%22M0%200h28v28H0z%22/%3E%3C/clipPath%3E%3C/defs%"
        "3E%3C/svg%3E"),
}

WALLET_JS = r"""
(function(){if(window.oiWallet||!window.oiWagmi)return;
var W=window.oiWagmi,C=null,KEY="oi.wallet",ACCEPTED=[1,42161,999,8453],H=document.documentElement;
var CH=window.BroadcastChannel?new BroadcastChannel("oi.session"):null;
var INSTALL=[["Rabby","https://rabby.io/"],["MetaMask","https://metamask.io/download/"],["Phantom","https://phantom.com/download"]],
  ICONS=__ICONS__;
function cfg(){return C||(C=W.config());}
(function(){var s=document.createElement("style");s.textContent=
  ".psheet.oiconn .scrim{z-index:200;background:var(--oi-scrim)}"+
  ".psheet.oiconn .pbox{z-index:201;left:50%;top:22vh;bottom:auto;transform:none;box-sizing:border-box;width:400px;max-width:none;margin-left:-200px;padding:0 20px 16px;"+
  "border:1px solid var(--oi-line2);border-radius:var(--oi-r-lg);background:var(--oi-panel);box-shadow:var(--oi-shadow);color:var(--oi-text)}.oiconn .pbox:focus{outline:0}"+
  ".oiconn svg{width:16px;height:16px;flex:none;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}"+
  ".oiconn .whd{display:flex;align-items:center;justify-content:space-between;height:52px;margin-bottom:4px}.oiconn .whd b{font-size:var(--oi-fs-phsm);font-weight:600}"+
  ".oiconn .x{display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;margin-right:-6px;padding:0;border:0;border-radius:var(--oi-r-sm);background:none;color:var(--oi-sub);cursor:pointer}"+
  ".oiconn .x:hover{background:var(--oi-hover);color:var(--oi-text)}.oiconn.busy .x{visibility:hidden}"+
  ".oiconn .wlist{display:flex;flex-direction:column;gap:8px;padding-bottom:4px}"+
  ".oiconn .wrow{display:flex;align-items:center;gap:12px;width:100%;height:48px;padding:0 14px;box-sizing:border-box;border:0;border-radius:var(--oi-r-md);background:var(--oi-chip);"+
  "color:var(--oi-text);font:500 var(--oi-fs-sm) var(--oi-font);text-align:left;text-decoration:none;white-space:nowrap;cursor:pointer}.oiconn .wrow:hover{background:var(--oi-hover)}"+
  ".oiconn .wrow img,.oiconn .wrow>i{flex:none;display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:var(--oi-r-sm);color:var(--oi-sub)}"+
  ".oiconn .wrow .wn{overflow:hidden;text-overflow:ellipsis}.oiconn .wrow .wi{display:inline-flex;align-items:center;gap:8px;margin-left:auto;color:var(--oi-sub);font-size:var(--oi-fs-xs)}"+
  ".oiconn .wrow .wi svg{width:14px;height:14px;margin-left:-4px}.oiconn.busy .wrow{background:var(--oi-chip);cursor:default}.oiconn.busy .wrow:not(.on){opacity:.4}"+
  //: A WALLET HAS BEEN ASKED: the words and the turning ring, in either window and in Settings' row
  ".oiask{display:inline-flex;align-items:center;gap:8px}.oiask i{flex:none;box-sizing:border-box;width:14px;height:14px;border:1.5px solid var(--oi-field);border-top-color:var(--oi-text);border-radius:50%;"+
  "animation:oiaskt .8s linear infinite}@keyframes oiaskt{to{transform:rotate(360deg)}}.arow small .oiask{gap:6px}.arow small .oiask i{width:12px;height:12px}"+
  //: WHAT FAILED, SAID OVER AN OPEN WINDOW: above its ground, and on a phone at the top, never on its button
  ".oitoast.oitop{z-index:210}@media (max-width:899px){.oitoast.oitop{top:calc(12px + env(safe-area-inset-top,0px))!important;bottom:auto!important}}"+
  "html.oi-closed .page,html.oi-closed .top .achip,html.oi-closed .cpop,html.oi-closed .cscrim,html.oi-closed body>iframe{visibility:hidden}"+
  ".oien .erows{margin:0;padding:4px 0 16px;list-style:none}.oien .erows li{display:flex;align-items:center;gap:10px;min-height:32px;font-size:var(--oi-fs-sm);line-height:17px}"+
  ".oien .erows svg{color:var(--oi-sub)}.oien .erows span span{white-space:nowrap}"+
  ".oien .eg{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;height:44px;padding:0;border:0;border-radius:var(--oi-r-md);background:var(--oi-up);color:var(--oi-bg);"+
  "font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}.oien .eg:disabled{background:var(--oi-chip);color:var(--oi-sub);cursor:default}"+
  ".oien .erev{display:flex;align-items:center;justify-content:center;gap:4px;height:40px;margin-top:8px;color:var(--oi-sub);font-size:var(--oi-fs-sm);text-decoration:none}"+
  ".oien .erev:hover{color:var(--oi-text)}.oien.busy .erev{opacity:.4;pointer-events:none}"+
  //: A PHONE: a sheet from the bottom, its handle, closed by its ground
  "@media (max-width:899px){.psheet.oiconn .pbox{left:0;right:0;top:auto;bottom:0;width:auto;margin:0;padding:0 16px calc(24px + env(safe-area-inset-bottom,0px));border-width:1px 0 0;border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0}"+
  ".psheet.oiconn .pbox::before{content:'';display:block;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}.oiconn .x{display:none}"+
  ".oiconn .whd{height:48px}.oiconn .whd b,.oiconn .wrow,.oien .eg,.oien .erev{font-size:var(--oi-fs-ph)}.oiconn .wrow{height:56px}.oiconn .wrow img,.oiconn .wrow>i{width:28px;height:28px}"+
  ".oiconn .wrow .wi,.oien .erows li{font-size:var(--oi-fs-phsm)}.oien .erows li{min-height:36px}.oien .eg{height:48px}.oien .erev{height:44px}}";
  document.head.appendChild(s);})();
function toast(t){if(!window.oiUI||!window.oiUI.toast)return;window.oiUI.toast(false,t,"");
  if(M||EM){var n=document.querySelectorAll(".oitoast");n[n.length-1].classList.add("oitop");}}
function svg(d){return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+d+'"></path></svg>';}
var CLOSE=svg("M6.5 6.5l11 11M17.5 6.5l-11 11"),OUT=svg("M8 16L17 7M9.5 7H17v7.5"),CHECK=svg("M5 12.5l4.5 4.5L19 7.5"),
  ASK='<span class="oiask">Confirm in wallet<i role="status" aria-label="Waiting"></i></span>';
//: THE KEYBOARD ENTERS THE WINDOW ITSELF (Tab reaches its first control, Enter presses nothing) and goes back, once it is
//: closed, to what opened it. ESCAPE CLOSES THE WINDOW ALONE, nothing under it — neither while the wallet is asked
function enter(w){var f=document.activeElement;w.tabIndex=-1;w.focus({preventScroll:true});
  return function(){if(f&&f.isConnected&&f!==document.body)f.focus({preventScroll:true});};}
document.addEventListener("keydown",function(e){if(e.key!=="Escape"||!(M||EM))return;e.preventDefault();e.stopPropagation();
  if(EM)unsheet();else shut();},true);
function post(path,body){return fetch(path,{method:"POST",cache:"no-store",credentials:"same-origin",
  headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(body)});}
//: A WALLET'S ERROR CODE, wherever wagmi or viem put it (the error, its cause)
function code(e){for(var i=0;e&&i<5;i++,e=e.cause){if(typeof e.code==="number")return e.code;}return null;}
function keep(id){try{localStorage.setItem(KEY,id);}catch(x){}}
function kept(){try{return localStorage.getItem(KEY);}catch(x){return null;}}
//: THE KEYS' MARK (`oi.gen`, `ui.LIVE_JS`) as it stands, and put back as it stood
function marks(){try{return [localStorage.getItem("oi.gen"),sessionStorage.getItem("oi.gen")];}catch(x){return null;}}
function unmark(m){if(!m)return;try{[localStorage,sessionStorage].forEach(function(st,i){
  if(m[i]===null)st.removeItem("oi.gen");else st.setItem("oi.gen",m[i]);});}catch(x){}}

// -- Connect ---------------------------------------------------------------------------------------------------------
var M=null,BUSY=false,UNW=null,BACK=null;
//: CLOSED OVER A PERSONAL PAGE'S EMPTY FRAME (`ui.connect_page`, `data-oi-arrive`; the whole-product review of
//: 2026-11-21: an empty black page left): nothing to show without a session — the Home, the default page
function shut(){if(!M||BUSY)return;M.remove();M=null;if(UNW){UNW();UNW=null;}BACK();
  if(H.hasAttribute("data-oi-arrive"))location.replace("/home/");}
//: THE WALLETS TO LIST: those announced (EIP-6963, one row per rdns, the first), else the lone window.ethereum as
//: « Browser wallet », else none
function wallets(){var seen={},out=[],plain=null;W.getConnectors(cfg()).forEach(function(c){
    if(c.id==="injected"){plain=c;return;}
    if(c.type!=="injected"||seen[c.id])return;seen[c.id]=1;out.push(c);});
  if(!out.length&&plain&&window.ethereum)out.push({oiPlain:true,c:plain,id:"injected",name:"Browser wallet"});
  return out;}
function icon(src){if(typeof src==="string"&&/^data:image\//.test(src)){var g=document.createElement("img");g.alt="";g.src=src;return g;}
  var i=document.createElement("i");i.innerHTML=svg("M5.5 6.5h13a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2zM3.5 10h17M16 14.5h1.5");return i;}
function draw(){if(!M||BUSY)return;var L=M.querySelector(".wlist"),on=L.contains(document.activeElement)?document.activeElement.getAttribute("data-wallet"):null;
  L.textContent="";var ws=wallets();
  if(!ws.length){INSTALL.forEach(function(w){var a=document.createElement("a");a.className="wrow";a.href=w[1];a.target="_blank";
      a.rel="noopener noreferrer";a.appendChild(icon(ICONS[w[0]]));
      var n=document.createElement("span");n.className="wn";n.textContent=w[0];a.appendChild(n);
      var t=document.createElement("span");t.className="wi";t.innerHTML="Install"+OUT;a.appendChild(t);L.appendChild(a);});return;}
  ws.forEach(function(w){var c=w.oiPlain?w.c:w,b=document.createElement("button");b.type="button";b.className="wrow";
    b.setAttribute("data-wallet",w.id);b.appendChild(icon(w.oiPlain?null:c.icon));
    var n=document.createElement("span");n.className="wn";n.textContent=String(w.name||c.name||"");b.appendChild(n);
    var t=document.createElement("span");t.className="wi";b.appendChild(t);
    b.onclick=function(){pick(c,w.id,b);};L.appendChild(b);if(w.id===on)b.focus({preventScroll:true});});}
function open(){if(M)return;M=document.createElement("div");M.className="psheet oiconn";
  M.innerHTML='<div class="scrim"></div><div class="pbox" role="dialog" aria-modal="true" aria-label="Connect">'+
    '<div class="whd"><b>Connect</b><button type="button" class="x" aria-label="Close">'+CLOSE+'</button></div><div class="wlist"></div></div>';
  M.querySelector(".scrim").onclick=shut;M.querySelector(".x").onclick=shut;
  document.body.appendChild(M);BACK=enter(M.querySelector(".pbox"));draw();UNW=W.watchConnectors(cfg(),{onChange:draw});
  //: THE ANNOUNCEMENTS ARRIVE ON THEIR OWN TIME: drawn again as they come, and once after a second
  setTimeout(draw,1000);}
//: THE WALLET ASKED (framing 107): its row says it, its icon kept, the others dimmed and off, nothing closes; then as it was
function settle(b,say){BUSY=false;if(M){M.classList.remove("busy");M.querySelector(".pbox").focus({preventScroll:true});}
  if(say)toast("Not signed in");draw();}
function pick(c,id,b){if(BUSY)return;BUSY=true;M.classList.add("busy");b.classList.add("on");
  [].forEach.call(M.querySelectorAll(".wrow"),function(r){r.disabled=true;});b.querySelector(".wi").innerHTML=ASK;
  var addr=null,connected=false;
  W.connect(cfg(),{connector:c}).then(function(r){connected=true;addr=r.accounts[0];var chain=r.chainId;
    if(ACCEPTED.indexOf(chain)>=0)return chain;
    //: NO CHAIN IMPOSED (plan A5 §4.2, I5): the wallet's if accepted, else Ethereum asked
    return c.switchChain({chainId:1}).then(function(){return 1;});})
  .then(function(chain){
    //: THIS BROWSER'S SESSION RESUMED, NO SIGNATURE (Vincent, 2026-11-19): the one its cookie names, if paused for this
    //: address and chain — the server's to judge. THE KEYS' MARK TURNED BEFORE, as before a verify (Codex adversarial
    //: review of 1987e26a), and put back when nothing was resumed: the sign-in that follows turns it itself
    var was=marks();if(window.oiGen)window.oiGen("s");
    return post("/api/account/resume",{address:addr,chainId:chain}).then(function(r){return r.ok?r:null;},function(){return null;})
    .then(function(r){if(r)return r;unmark(was);return post("/api/account/challenge",{address:addr,chainId:chain})
      .then(function(r){if(!r.ok)throw new Error("challenge "+r.status);return r.json();})
      .then(function(j){var msg=j.message;return W.signMessage(cfg(),{connector:c,account:addr,message:msg}).then(function(sig){
        //: THE KEYS' MARK TURNED BEFORE THE COOKIE CAN ARRIVE (Codex adversarial review of 1987e26a): a tab closed between
        //: the two never leaves the new session under the former mark
        if(window.oiGen)window.oiGen("s");return post("/api/account/verify",{message:msg,signature:sig});});});});})
  .then(function(r){if(!r.ok)throw new Error("verify "+r.status);keep(id);
    window.oiLeaving=true;if(CH)CH.postMessage("opened");if(window.oiVisitor)window.oiVisitor(false);
    H.classList.add("oi-closed");location.replace(location.href);})
  .catch(function(e){var k=code(e);if(window.console)console.info("oi-wallet: not signed in",k,e&&e.message);
    //: WAGMI'S CONNECTION UNDONE, for a next try (a connector connected twice is refused by wagmi)
    if(connected)W.disconnect(cfg(),{connector:c}).catch(function(){});
    settle(b,k!==4001);});}

// -- the session: the watch, the ordered close -----------------------------------------------------------------------
var SHOWN=null,NOW=null,P=null,ENDING=false,FAILED=false,LK=false,PR=null,PW=new Promise(function(r){PR=r;}),TO=null,
  HARD=false;
function mask(){H.classList.add("oi-closed");[].forEach.call(document.querySelectorAll(".page"),function(p){p.setAttribute("inert","");});}
function unmask(){H.classList.remove("oi-closed");[].forEach.call(document.querySelectorAll(".page"),function(p){p.removeAttribute("inert");});}
//: CLOSE, IN ORDER (plan A5 §5, B1, B2): masked first; the session asked — another tab may have opened the wallet's own
//: already: then only reloaded —; else signed out with the address shown — PAUSED (Vincent, 2026-11-19), the wallet
//: connected again resumes it without a signature; CLOSED after « Disable trading » (`HARD`) —, its answer awaited
//: under the mask; a failure stays masked, never reloads (a reload would show the account still open), tried again on the next event. Closed by
//: « Sign out » or « Disable trading » (`TO`): the Home, never the page again (scene S-A, Vincent 2026-11-19: an
//: account's page loaded again for a visitor opened the Connect window by itself)
function out(hard){return post("/api/account/signout",hard?{address:SHOWN,close:true}:{address:SHOWN});}
function end(){if(ENDING)return;ENDING=true;FAILED=false;mask();var sent=false;
  function send(){sent=HARD;return out(sent);}
  //: A CLOSE ARMED WHILE A PAUSE WAS UNDER WAY (« Disable trading » pressed, then a wallet's event; Codex adversarial
  //: reviews of 72b277e1 and a834d040): sent, its answer awaited, before the page is left — judged and left in one tick,
  //: never a session left resumable after « Disable trading »
  function leave(r){if(r.status!==204&&r.status!==409)throw r.status;
    if(r.status===204&&HARD&&!sent)return send().then(leave);
    if(r.status===204&&window.oiGen)window.oiGen("v");if(r.status===204&&window.oiVisitor)window.oiVisitor(true);
    window.oiLeaving=true;if(CH)CH.postMessage("closed");location.replace(TO||location.href);}
  fetch("/api/account/me",{cache:"no-store",credentials:"same-origin"}).then(function(r){if(!r.ok)throw r.status;return r.json();})
  .then(function(me){if(me.address&&NOW&&me.address===NOW&&me.address!==SHOWN){location.replace(location.href);return;}
    return send().then(leave);})
  .catch(function(e){ENDING=false;FAILED=true;if(window.console)console.info("oi-wallet: session not closed yet",e);});}
function seen(accts){var a=accts&&accts[0]?String(accts[0]).toLowerCase():null;
  if(!a)return locked();NOW=a;LK=false;if(a===SHOWN){if(!ENDING&&!FAILED)unmask();return;}end();}
//: LOCKED IS NO DISCONNECT (plan A5 §5, I1): no account and the site's permission kept — masked and inert until the
//: same address comes back; the permission gone, or no way to ask it: closed
function locked(){LK=true;mask();if(!P)return end();P.request({method:"wallet_getPermissions"}).then(function(ps){
    var has=(ps||[]).some(function(p){return p&&p.parentCapability==="eth_accounts";});if(!has)end();})
  .catch(function(){end();});}
//: ANOTHER TAB OPENED OR CLOSED A SESSION, OR THE PAGE CAME BACK FROM THE BROWSER'S CACHE (plan A5 §5, lot L3): masked,
//: the session asked — still the address shown, the mask falls; another or none, the same address loaded again, never
//: a sign-out (the session there is another tab's); unanswered, masked
function recheck(){if(ENDING)return;mask();fetch("/api/account/me",{cache:"no-store",credentials:"same-origin"})
  .then(function(r){if(!r.ok)throw r.status;return r.json();})
  .then(function(me){if(me.address!==SHOWN)return location.replace(location.href);if(!ENDING&&!FAILED&&!LK)unmask();})
  .catch(function(){});}
//: ONLY THE PAGE ON TOP LISTENS (plan A5 §5, I7): a frame of ours (Strategies' sheet) is masked and reloaded with it
//: RESTORED BY THE BROWSER ONLY (`isTrusted`; Testnet journey of 2026-11-23): the `pageshow` the page dispatches itself
//: to read its parts again (`ui.SIGNED_JS`, `again`: 0, 2 and 6 s after « Enable trading ») restores nothing — it
//: masked the whole page three times, the session unchanged
function watch(address){if(SHOWN||window!==window.top)return;SHOWN=String(address||"").toLowerCase();if(!SHOWN)return;
  if(CH)CH.onmessage=recheck;window.addEventListener("pageshow",function(e){if(e.persisted&&e.isTrusted)recheck();});
  //: THE WALLET RETAINED, LOOKED FOR EACH HALF SECOND AMONG THE ANNOUNCEMENTS; still gone after three: the session closed
  var tries=0;cfg();setTimeout(function look(){var id=kept(),c=W.getConnectors(cfg()).filter(function(x){return x.id===id;})[0];
    if(!c&&++tries<6)return setTimeout(look,500);
    if(!c){if(window.console)console.info("oi-wallet: the wallet retained is not announced",id);return end();}
    c.getProvider().then(function(p){if(!p)return end();P=p;PR(p);
      //: WHAT THE WALLET SAYS, IN THE CONSOLE: the trial with real wallets reads it (plan A5 §3.2)
      p.on("accountsChanged",function(a){if(window.console)console.info("oi-wallet: accountsChanged",a);seen(a);});
      p.on("chainChanged",function(c){if(window.console)console.info("oi-wallet: chainChanged",c);end();});
      p.on("disconnect",function(e){if(window.console)console.info("oi-wallet: disconnect",e&&e.code);end();});
      //: THE CHAIN AT THE PAGE'S START (Codex adversarial review of #1390): changed while no page was open, closed now
      return Promise.all([p.request({method:"eth_accounts"}),p.request({method:"eth_chainId"}),
        fetch("/api/account/me",{cache:"no-store"}).then(function(r){return r.ok?r.json():{};},function(){return {};})])
      .then(function(r){if(r[2].chainId&&parseInt(r[1],16)!==r[2].chainId){
          if(window.console)console.info("oi-wallet: another chain than the session's",r[1]);return end();}seen(r[0]);});})
    .catch(function(){end();});},1000);
  document.addEventListener("visibilitychange",function(){if(document.visibilityState==="visible"&&FAILED)end();});}
function signOut(a,hard){if(!SHOWN){a=a||H.getAttribute("data-account");if(!a)return;SHOWN=String(a).toLowerCase();}NOW=null;
  TO="/home/";if(hard)HARD=true;end();}

// -- trading (trading plan, lots L1, L2): the signer, « Enable trading » (sheet 03), the signed gestures -------------
//: THE SIGNER, an invisible frame of its own origin (`orders/signer`): asked by message, answered to this origin only
var SG=null,SO=null,SQ={},SN=0,J=null,JP=null,COIN=null,EM=null,EB=false,DONE=null,EW=null,EBACK=null;
function signer(o){if(SG)return SG;SO=o;window.addEventListener("message",function(e){
    if(e.origin!==SO||!e.data)return;var f=SQ[e.data.id];if(f){delete SQ[e.data.id];f(e.data);}});
  return SG=new Promise(function(ok){var f=document.createElement("iframe");f.hidden=true;f.title="signer";
    f.onload=function(){ok(f.contentWindow);};f.src=o+"/";document.body.appendChild(f);});}
function ask(m){return SG.then(function(w){return new Promise(function(ok,ko){var id=++SN,t=setTimeout(function(){
    delete SQ[id];ko(new Error("signer"));},10000);
  SQ[id]=function(r){clearTimeout(t);if(r.ok)ok(r.result);else ko(new Error(r.error));};
  w.postMessage(Object.assign({},m,{id:id}),SO);});});}
function json(r){if(!r.ok)throw new Error("status "+r.status);return r.json();}
//: THE MAIN WALLET'S SECOND SIGNATURE (mandate §5): an approval of Hyperliquid, typed data the server built, on the
//: session's chain; then sent back to be checked, relayed and read back
function approve(x){return PW.then(function(p){return p.request({method:"eth_signTypedData_v4",params:[J.account,JSON.stringify(x.typed)]});})
  .then(function(sig){return post("/api/orders/agent/approve",{id:x.id,signature:sig});}).then(json);}
//: THE ACCOUNT'S TRADING, read once: its signer's origin, its agent, its end; its wallet listened to (plan A5 §5)
function agent(){return JP||(JP=fetch("/api/orders/agent",{cache:"no-store"}).then(json).then(function(j){J=j;signer(j.signer);
  watch(j.account);return j;}).catch(function(e){JP=null;throw e;}));}
//: « ENABLE TRADING » PRESSED (the ticket's, lot L2): its sheet; enabled, `done` — the page reads its ticket again
//: SETTINGS' « RENEW » (`renew`): the same window and the same gesture, its own words
function enableIn(coin,done,renew){var w=renew?["Renew trading","Renew","Trading not renewed"]:["Enable trading","Enable trading","Trading not enabled"];
  COIN=coin;DONE=done;agent().then(function(){sheet(w);}).catch(function(){toast(w[2]);});}
function day(ms){return new Date(ms).toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"});}
function sheet(w){if(EM)return;EW=w;EM=document.createElement("div");EM.className="psheet oiconn oien";
  EM.innerHTML='<div class="scrim"></div><div class="pbox" role="dialog" aria-modal="true" aria-label="'+w[0]+'">'+
    '<div class="whd"><b>'+w[0]+'</b><button type="button" class="x" aria-label="Close">'+CLOSE+'</button></div><ul class="erows">'+
    ['Can trade on your whole account and <span>sub-accounts</span>','Cannot withdraw or transfer','Trading key, kept in this browser',
     'Valid until '+day(J.until)].map(function(r){return "<li>"+CHECK+"<span>"+r+"</span></li>";}).join("")+
    '</ul><button type="button" class="eg">'+w[1]+'</button>'+
    '<a class="erev" target="_blank" rel="noopener noreferrer">Revoke on Hyperliquid'+OUT+'</a></div>';
  EM.querySelector(".erev").href=J.revoke;[".scrim",".x"].forEach(function(s){EM.querySelector(s).onclick=unsheet;});
  EM.querySelector(".eg").onclick=enable;document.body.appendChild(EM);EBACK=enter(EM.querySelector(".pbox"));}
function unsheet(){if(EM&&!EB){EM.remove();EM=null;EBACK();}}
//: « ENABLE TRADING »: A NEW KEY made in the signer, the one in use kept until the new agent is recorded (2026-12-22: a
//: « Renew » refused left this browser unable to trade), then replaced (trading plan rev. 2 §3: a second
//: browser enabling trading replaces the first one's agent, under the same name; an agent's address never approved again
//: once replaced), its approval signed by the wallet, read back at Hyperliquid — then enabled, said at once (Codex
//: adversarial review of 567ebbce: an approved agent is never hidden by what follows).
//: Refused in the wallet (4001): the sheet stays, nothing said; any other failure: « Trading not enabled » (« renewed »)
function enable(){if(EB)return;EB=true;var g=EM.querySelector(".eg"),v=EM.querySelector(".erev"),w=EW;
  EM.classList.add("busy");v.inert=g.disabled=true;g.innerHTML=ASK;
  //: THE NEW KEY'S ADDRESS NEVER CARRIED BY THIS PAGE (security review 2026-11-18, I3): the signer registers it with our
  //: server itself, from its own origin with the session's cookie; the approval asked is of that agent alone
  ask({type:"renew",account:J.account}).then(function(){return post("/api/orders/agent/approval",{});})
  .then(json).then(approve).then(function(x){J.agent=x.agent;EB=false;unsheet();if(DONE)DONE();if(COIN)first();})
  .catch(function(e){EB=false;EM.classList.remove("busy");v.inert=g.disabled=false;g.textContent=w[1];g.focus({preventScroll:true});
    if(window.console)console.info("oi-wallet: trading not enabled",e&&e.message);
    if(code(e)!==4001)toast(w[2]);});}
//: « DISABLE TRADING » (lot L6; mandate §5, three gestures never confused): the main wallet approves, under the agent's
//: name, an address our server made and no key exists for — the agent replaced, read back at Hyperliquid —; then this
//: browser's key erased, then the session closed — never paused: the next connection signs. Refused in the wallet:
//: nothing; failed: « Trading not disabled », nothing erased, the session kept. THE CLOSE ARMED FROM THE PRESS (Codex
//: adversarial review of a834d040): a wallet's event while the approval or the erasure is awaited closes — never pauses
//: — and leads to the Home; disarmed if « Disable trading » fails with no close under way
//: `on`, THE PAGE TOLD (framing 107): "asked", its row says « Confirm in wallet »; "back", refused or failed, as it was; "done",
//: before the session is closed — the Home says it
var DB=false;
function disable(on){if(DB)return;DB=true;HARD=true;TO="/home/";tell("asked");
  function tell(what){try{if(on)on(what,ASK);}catch(x){}}
  agent().then(function(){return post("/api/orders/agent/disable",{});}).then(json)
  .then(approve).then(function(){return ask({type:"erase",account:J.account}).catch(function(){});})
  .then(function(){tell("done");signOut(J.account,true);})
  .catch(function(e){DB=false;if(!ENDING){HARD=false;TO=null;}tell("back");
    if(window.console)console.info("oi-wallet: trading not disabled",e&&e.message);
    if(code(e)!==4001)toast("Trading not disabled");});}
//: THE FIRST SIGNED ACTION: the market's leverage as Hyperliquid holds it, re-sent unchanged — the new key proved end to
//: end; refused, changed meanwhile or unanswered: « Signed action not confirmed »
function first(){var id;post("/api/orders/prepare",{coin:COIN}).then(json)
  .then(function(x){id=x.id;return ask({type:"sign",account:J.account,prep:x.id,shown:x.shown});})
  .then(function(sig){return post("/api/orders/relay",{id:id,signature:sig});}).then(json)
  .catch(function(e){if(window.console)console.info("oi-wallet: first signed action",e&&e.message);toast("Signed action not confirmed");});}
//: A GESTURE SIGNED HERE (trading plan, lot L2): the account's sequence until it ends — each step prepared by our
//: server, its action fetched and checked by the signer, signed, relayed; an answer unread waits for its expiry. Its end
//: said (« Not filled », « Closed »…), nothing when the position is open
//: THIS BROWSER'S KEY, USABLE (trading plan rev. 2 §3; mandate §5: erasing it here never revokes it): the agent
//: the server records — read anew, never the one kept — is one whose key its signer holds — asked, never made. None
//: held, or another (another browser enabled since): false — « Enable trading »
function keyed(){JP=null;return agent().then(function(j){var a=j.agent&&j.agent.address;if(!a)return false;
  a=String(a).toLowerCase();return ask({type:"address",account:j.account,agent:a}).then(function(k){return k===a;});});}
//: A GESTURE WITHOUT A USABLE KEY: refused, the page offers « Enable trading » — never the signer's words
function nokey(){var e=new Error("Enable trading");e.enable=true;return e;}
//: WHAT THE PAGE MAY SAY OF A GESTURE'S FAILURE: the server's words (`say`), else « Not done » — never a developer's text
function said(t){var e=new Error(t);e.say=t;return e;}
function sleep(ms){return new Promise(function(ok){setTimeout(ok,Math.min(Math.max(ms,0),31000));});}
function answer(r){return r.json().catch(function(){return {};}).then(function(j){if(r.ok)return j;
  var e=j.enable?nokey():said(j.say||"Not done");e.status=r.status;throw e;});}
//: EACH STEP TIMED IN THE CONSOLE, ONE LINE (the Testnet rehearsal of 2026-11-18: 10.7 s a limit placed): its prepare,
//: its signature — the signer's fetch of the action and its signing —, its relay; the key's check before the first
function since(t){return Math.round(performance.now()-t);}
function timing(t){if(window.console)console.info("oi-timing "+t);}
function run(coin,gesture,quote,price,extra){var n=0,gid=Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(16)),function(b){
  return (b<16?"0":"")+b.toString(16);}).join("");
  function step(){if(++n>24)throw said("Not done");var t0=performance.now();
  return post("/api/orders/prepare",Object.assign({coin:coin,gesture:gesture,quote:quote,price:price,gid:gid},extra||{}))
    .then(answer).then(function(x){var tp="prepare "+since(t0)+" ms";
    if(x.done){timing(gesture+" #"+n+" "+tp+" → done");return x.say||"";}
    if(x.wait){timing(gesture+" #"+n+" "+tp+" → wait "+x.wait+" ms");return sleep(x.wait).then(step);}
    return relay(x,tp+" · ");});}
  //: THE NEXT STEP AS THE RELAY THAT ANSWERS PREPARED IT (the Testnet rehearsal of 2026-11-18: a preparation asked
  //: between two relays), signed and relayed at once — its relay reads it again before sending it
  function relay(x,tp){var t1=performance.now(),k=gesture+" #"+n+" "+x.step+": "+tp,t2=0;
    return ask({type:"sign",account:J.account,prep:x.id,shown:x.shown}).catch(function(e){
      //: THE KEY GONE OR REPLACED SINCE THE PRESS (another browser enabled meanwhile): nothing signed — « Enable trading »
      if(/^(no key|another agent)$/.test(e&&e.message))throw nokey();
      //: NOT GIVEN TO SIGN (security review 2026-11-18, I1): the step's checks, run when the signer fetches it, refused
      //: it — what was placed removed —, or another step is due: nothing signed, the next step asked of the server
      //: HALF A SECOND LATER (Testnet session of 2026-11-23: six rounds of reads in four seconds, each refused)
      if((e&&e.message)==="not prepared")return null;
      throw e;}).then(function(sig){if(sig===null){timing(k+"not given → asked again");return sleep(500).then(step);}t2=performance.now();
      k+="sign "+since(t1)+" ms · relay ";
      return post("/api/orders/relay",{id:x.id,signature:sig}).then(answer).then(function(r){
        timing(k+since(t2)+" ms → "+(r.done?"done":r.wait?"wait "+r.wait+" ms":r.id?"next prepared":"next"));
        if(r.done)return r.say||"";if(r.wait)return sleep(r.wait).then(step);
        if(!r.id)return step();if(++n>24)throw said("Not done");return relay(r,"");},
        //: A RELAY UNANSWERED OR REFUSED: the next step is the server's to decide, never assumed
        function(){timing(k+since(t2)+" ms → unanswered or refused");return sleep(1000).then(step);});});}
  //: THE KEY CHECKED BEFORE ANYTHING IS PREPARED (trading plan rev. 2 §3): none usable here, nothing asked of the server
  var tk=performance.now();
  return keyed().then(function(ok){timing(gesture+" key checked "+since(tk)+" ms");if(!ok)throw nokey();return step();});}
window.oiWallet={open:open,watch:watch,signOut:signOut,enable:enableIn,run:run,keyed:keyed,disable:disable};})();
"""
WALLET_JS = WALLET_JS.replace("__ICONS__", json.dumps(ICONS))


@functools.lru_cache(maxsize=1)
def _vendor() -> str:
    return VENDOR.read_text()


def script() -> str:
    """`oi-wallet.js`: the wagmi library committed, then the page's module."""
    return _vendor() + "\n" + WALLET_JS
