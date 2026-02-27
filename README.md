# ⚡ IBKR → Discord Trade Forwarder

> **Real-time trade execution notifications from Interactive Brokers (TWS / IB Gateway) to Discord.**
> Supports **2 accounts simultaneously**, each forwarding to its own Discord channel.

---

## 🖥️ GUI Dashboard Preview

| Section                      | Description                                                                   |
| ---------------------------- | ----------------------------------------------------------------------------- |
| **Account A / B Tabs** | Full settings per account — IBKR connection, Discord webhook, message format |
| **Status Badges**      | Live / Connecting / Disconnected indicators                                   |
| **Activity Log**       | All fills and Discord sends visible in real-time                              |
| **Test Button**        | Send a sample embed to verify your webhook                                    |
| **Setup Guide**        | Built-in step-by-step instructions                                            |

---

## 🚀 Quick Start

### 1. Install Python 3.9+

Download from https://www.python.org — make sure to tick **"Add Python to PATH"**.

### 2. Install Dependencies

```
pip install ibapi customtkinter Pillow requests
```

Or just double-click **`run.bat`** — it installs everything automatically.

### 3. Configure IBKR TWS / IB Gateway

- Open TWS or IB Gateway and log into your account
- Go to: **Edit → Global Configuration → API → Settings**
- ✅ Check **"Enable ActiveX and Socket Clients"**
- ✅ Uncheck **"Read-Only API"**
- Note the **Socket Port** (defaults below)

| App        | Mode  | Port |
| ---------- | ----- | ---- |
| TWS        | Live  | 7496 |
| TWS        | Paper | 7497 |
| IB Gateway | Live  | 4001 |
| IB Gateway | Paper | 4002 |

### 4. Create Discord Webhooks

- Go to your Discord server → Channel Settings → Integrations
- Click **New Webhook**, give it a name, copy the URL
- Repeat for the second channel if using 2 accounts

### 5. Launch & Configure

```
python main.py
```

- Open the **Account A** tab → enter TWS port + Discord webhook URL
- Click **"🔔 Test Msg"** to verify the webhook
- Click **"▶ Start"** to begin live monitoring
- Repeat for **Account B** if needed


---

## ⚙️ How It Works

```
TWS/IB Gateway
      │
      │  (Socket API — execDetails callback)
      ▼
 IBKRClient (Python)
      │
      │  on_fill event
      ▼
 TradeSession
      │
      │  Formats message
      ▼
 DiscordSender  ──────►  Discord Webhook  ──────►  Your Channel
```

1. **IBKRClient** connects to TWS/Gateway via the native `ibapi` socket
2. When a trade is **filled**, the `execDetails` callback fires instantly
3. `commissionReport` arrives milliseconds later with commission + realized P&L
4. **DiscordSender** builds a rich embed and POSTs it to your webhook
5. Message appears in Discord in **< 1 second** from fill

---

## 🎨 Discord Message Format (Embed)

```
📈 New Trade Executed
━━━━━━━━━━━━━━━━━━━━━━━━━
Symbol    Side          Qty
AAPL      🟢 BUY        100

Fill Price     Avg Price     Order ID
USD 182.50     182.50        1234567

Commission     Realized P&L
USD 0.35       🟢 +USD 47.25
━━━━━━━━━━━━━━━━━━━━━━━━━
IBKR Trade Forwarder • 2025-02-26 19:32:01
```

All fields are **configurable** in the GUI.

---

## ❓ FAQ

**Q: Can I run 2 accounts at the same time?**
A: Yes — Account A connects to TWS (port 7496/7497) and Account B connects to IB Gateway (port 4001/4002) simultaneously.

**Q: Will it miss trades when it's not running?**
A: Any fills that happen while the app is closed will NOT be sent. IBKR only delivers fills while the API is connected.

**Q: Does it work for paper trading?**
A: Yes, use ports 7497 (TWS paper) or 4002 (IB Gateway paper).

**Q: Can I customize the message further?**
A: Yes — edit the embed builder in `core/discord_sender.py` for full control.

---

## 📋 Requirements

- Python 3.9+
- IBKR TWS or IB Gateway (any recent version)
- `ibapi` — official IBKR Python API
- `customtkinter` — modern GUI library
- `requests` — HTTP for Discord webhooks
- `Pillow` — image support

---

*Built for hdstaffing — IBKR to Discord Trade Forwarder v1.0*
