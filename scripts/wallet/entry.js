// THE WALLET LIBRARY OF THE CONNECT WINDOW (plan A5, lot L2, variant (a); Vincent 2026-11-17: « Garde wagmi comme choix
// ratifié »): @wagmi/core and viem, bundled once by build.sh, served from our own origin at the head of oi-wallet.js.
// What the page's module (`momentum_breakout/wallet.py`) uses, nothing else: the browser's wallets (EIP-6963 and
// window.ethereum), connect, sign a message, switch a chain, disconnect. NO STORAGE (`storage: null`: no address kept
// in the browser), NO TRANSPORT EVER CALLED (each chain's transport refuses: the page never reads a chain through us).
import { createConfig, connect, disconnect, getConnectors, watchConnectors, signMessage, injected } from '@wagmi/core'
import { custom } from 'viem'
import { mainnet, arbitrum, base, hyperEvm } from 'viem/chains'

const none = custom({ request: () => Promise.reject(new Error('no transport')) })

function config () {
  return createConfig({
    chains: [mainnet, arbitrum, hyperEvm, base],
    connectors: [injected()],
    multiInjectedProviderDiscovery: true,
    storage: null,
    ssr: false,
    transports: { [mainnet.id]: none, [arbitrum.id]: none, [hyperEvm.id]: none, [base.id]: none }
  })
}

window.oiWagmi = { config, connect, disconnect, getConnectors, watchConnectors, signMessage }
