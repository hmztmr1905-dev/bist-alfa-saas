import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(
    page_title="BIST Alfa | Strateji & Backtest SaaS",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown(
    '<meta name="google-site-verification" content="_YtySBRjLmPQlCAYVhL-ZpH2qSg3sGa9W1IyEZlCDWE" />',
    unsafe_allow_html=True
)

components.html(
    """
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-D8WTJYZ2TN"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){dataLayer.push(arguments);}
      gtag('js', new Date());
      gtag('config', 'G-D8WTJYZ2TN');
    </script>
    """,
    height=0,
)

st.markdown("""
<style>
    .stApp { background-color: #0b0f19; color: #f1f5f9; }
    div[data-testid="metric-container"] {
        background-color: #111827;
        border: 1px solid #1f2937;
        padding: 16px;
        border-radius: 12px;
    }
    .pro-badge {
        background: linear-gradient(90deg, #2563eb, #7c3aed);
        color: white;
        padding: 4px 10px;
        border-radius: 6px;
        font-weight: bold;
        font-size: 12px;
    }
    .free-badge {
        background-color: #374151;
        color: #d1d5db;
        padding: 4px 10px;
        border-radius: 6px;
        font-weight: bold;
        font-size: 12px;
    }
    .stTabs [data-baseweb="tab-list"] { gap: 12px; }
    .stTabs [data-baseweb="tab"] {
        background-color: #111827;
        border-radius: 8px;
        padding: 10px 20px;
        color: #9ca3af;
    }
    .stTabs [aria-selected="true"] {
        background-color: #2563eb !important;
        color: #ffffff !important;
    }
</style>
""", unsafe_allow_html=True)

FREE_BIST = ["THYAO.IS", "BIMAS.IS", "ASELS.IS"]

ALL_BIST = [
    "THYAO.IS", "BIMAS.IS", "ASTOR.IS", "ASELS.IS", "TUPRS.IS",
    "KCHOL.IS", "AKBNK.IS", "YKBNK.IS", "EREGL.IS", "SISE.IS",
    "FROTO.IS", "TOASO.IS", "SAHOL.IS", "PETKM.IS", "SASA.IS",
    "HEKTS.IS", "KONTR.IS", "MIATK.IS", "ENKAI.IS", "UFUK.IS"
]

PAYMENT_LINK = "https://www.shopier.com/BistAlfa/53585054"


def check_license_key(key: str) -> bool:
    """Girilen 9 haneli sayısal lisans anahtarını gizli kasadan doğrular."""
    clean_key = key.strip()
    if not clean_key:
        return False
    try:
        if "PRO_KEYS" in st.secrets and clean_key in st.secrets["PRO_KEYS"]:
            return True
    except Exception:
        pass
    return False


@st.cache_data(ttl=300)
def fetch_bist_data(ticker: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
    try:
        df = yf.download(ticker, period=period, interval=interval, progress=False, auto_adjust=True)
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df.dropna().copy()
    except Exception:
        return pd.DataFrame()


def calculate_indicators(df: pd.DataFrame, fast_ema: int, slow_ema: int, rsi_period: int) -> pd.DataFrame:
    data = df.copy()
    data["EMA_Fast"] = data["Close"].ewm(span=fast_ema, adjust=False).mean()
    data["EMA_Slow"] = data["Close"].ewm(span=slow_ema, adjust=False).mean()

    delta = data["Close"].diff()
    gain = delta.where(delta > 0, 0.0).rolling(window=rsi_period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(window=rsi_period).mean()
    rs = gain / loss.replace(0, 1e-9)
    data["RSI"] = (100 - (100 / (1 + rs))).fillna(50)
    return data


def run_backtest(df: pd.DataFrame, initial_capital: float, commission_pct: float, rsi_buy_max: int, rsi_sell_min: int):
    cash = initial_capital
    shares = 0.0
    in_position = False
    entry_price = 0.0
    entry_date = None

    equity_curve = []
    trades = []
    buy_signals = []
    sell_signals = []

    comm_rate = commission_pct / 100.0

    for idx, row in df.iterrows():
        price = float(row["Close"])
        ema_f = float(row["EMA_Fast"])
        ema_s = float(row["EMA_Slow"])
        rsi = float(row["RSI"])

        if not in_position and ema_f > ema_s and rsi < rsi_buy_max:
            shares = (cash * (1 - comm_rate)) / price
            cash = 0.0
            in_position = True
            entry_price = price
            entry_date = idx
            buy_signals.append((idx, price))

        elif in_position and (ema_f < ema_s or rsi > rsi_sell_min):
            cash = (shares * price) * (1 - comm_rate)
            pnl_pct = ((price - entry_price) / entry_price) * 100
            trades.append({
                "Alış Tarihi": str(entry_date)[:10],
                "Alış Fiyatı (₺)": round(entry_price, 2),
                "Satış Tarihi": str(idx)[:10],
                "Satış Fiyatı (₺)": round(price, 2),
                "Kâr / Zarar (%)": round(pnl_pct, 2),
                "Durum": "Kâr" if pnl_pct > 0 else "Zarar"
            })
            shares = 0.0
            in_position = False
            sell_signals.append((idx, price))

        current_equity = cash + (shares * price)
        equity_curve.append(current_equity)

    df_result = df.copy()
    df_result["Equity"] = equity_curve
    df_result["BuyHold"] = initial_capital * (df_result["Close"] / float(df_result["Close"].iloc[0]))

    final_equity = equity_curve[-1]
    total_return_pct = ((final_equity - initial_capital) / initial_capital) * 100
    buy_hold_pct = ((float(df_result["BuyHold"].iloc[-1]) - initial_capital) / initial_capital) * 100

    rolling_max = df_result["Equity"].cummax()
    drawdown = ((df_result["Equity"] - rolling_max) / rolling_max) * 100
    max_drawdown = float(drawdown.min())

    win_trades = [t for t in trades if t["Kâr / Zarar (%)"] > 0]
    win_rate = (len(win_trades) / len(trades) * 100) if trades else 0.0

    metrics = {
        "final_equity": final_equity,
        "total_return_pct": total_return_pct,
        "buy_hold_pct": buy_hold_pct,
        "max_drawdown": max_drawdown,
        "win_rate": win_rate,
        "total_trades": len(trades),
        "in_position": in_position
    }
    return df_result, trades, buy_signals, sell_signals, metrics


# --- SOL PANEL: ÜYELİK VE LİSANS KONTROLÜ ---
st.sidebar.title("⚡ BIST Alfa SaaS")

if "is_pro" not in st.session_state:
    st.session_state.is_pro = False

license_input = st.sidebar.text_input("🔑 9 Haneli Pro Lisans Kodu", type="password", placeholder="Örn: 123456789")
if license_input.strip():
    if check_license_key(license_input):
        st.session_state.is_pro = True
    else:
        st.session_state.is_pro = False
        st.sidebar.error("Geçersiz lisans kodu!")

is_pro = st.session_state.is_pro

if is_pro:
    st.sidebar.markdown('<span class="pro-badge">👑 PRO ÜYELİK AKTİF</span>', unsafe_allow_html=True)
else:
    st.sidebar.markdown('<span class="free-badge">ÜCRETSİZ PLAN</span>', unsafe_allow_html=True)
    st.sidebar.info("Tüm 20+ BIST hissesi, 5 yıllık backtest ve Pine Script v5 kodu için Pro'ya geçin.")
    st.sidebar.link_button("🚀 Pro Lisans Satın Al (₺199/Ay)", PAYMENT_LINK, use_container_width=True)

st.sidebar.markdown("---")

# --- HİSSE VE STRATEJİ AYARLARI ---
available_stocks = ALL_BIST if is_pro else FREE_BIST
selected_preset = st.sidebar.selectbox("Hisse Seçin (BIST)", available_stocks, index=1)

if is_pro:
    custom_ticker = st.sidebar.text_input("Özel Hisse Kodu (Örn: GARAN.IS)", value="")
else:
    custom_ticker = ""
    st.sidebar.caption("🔒 Özel hisse arama sadece Pro üyelerde açıktır.")

ticker = custom_ticker.strip().upper() if custom_ticker.strip() else selected_preset
if not ticker.endswith(".IS"):
    ticker += ".IS"

period_options = ["6mo", "1y", "2y", "5y"] if is_pro else ["6mo", "1y"]
period = st.sidebar.selectbox("Test Zaman Aralığı", period_options, index=1)
initial_capital = st.sidebar.number_input("Başlangıç Sermayesi (₺)", min_value=1000, value=100000, step=5000)
commission_pct = st.sidebar.number_input("Komisyon Oranı (%)", min_value=0.0, max_value=2.0, value=0.2, step=0.05)

st.sidebar.markdown("---")
st.sidebar.subheader("🎯 Strateji Parametreleri")
fast_ema = st.sidebar.slider("Hızlı EMA Periyodu", 5, 50, 9)
slow_ema = st.sidebar.slider("Yavaş EMA Periyodu", 15, 200, 21)
rsi_period = st.sidebar.slider("RSI Periyodu", 7, 28, 14)
rsi_buy_max = st.sidebar.slider("Alış İçin Maksimum RSI", 50, 85, 68)
rsi_sell_min = st.sidebar.slider("Kâr Al / Satış RSI Eşiği", 65, 95, 82)

# --- ANA EKRAN SEKMELERİ ---
tab1, tab2, tab3 = st.tabs([
    "📊 Strateji Backtest Motoru",
    "🔍 Canlı BIST Sinyal Tarayıcı",
    "💻 TradingView Pine Script v5"
])

with tab1:
    st.header(f"{ticker.replace('.IS', '')} — Algoritmik Backtest Analizi")
    raw_df = fetch_bist_data(ticker, period=period)

    if raw_df.empty:
        st.error(f"'{ticker}' için veri bulunamadı. Hisse kodunu doğru yazdığından emin ol (Örn: THYAO.IS).")
    else:
        ind_df = calculate_indicators(raw_df, fast_ema, slow_ema, rsi_period)
        res_df, trades, buys, sells, m = run_backtest(
            ind_df, initial_capital, commission_pct, rsi_buy_max, rsi_sell_min
        )

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Son Bakiye", f"₺{m['final_equity']:,.0f}", f"{m['total_return_pct']:+.2f}%")
        c2.metric("Al-Tut (Buy & Hold)", f"{m['buy_hold_pct']:+.2f}%", f"Fark: {m['total_return_pct'] - m['buy_hold_pct']:+.2f}%")
        c3.metric("Başarı Oranı (Win Rate)", f"%{m['win_rate']:.1f}", f"{m['total_trades']} İşlem")
        c4.metric("Maks. Erime (Drawdown)", f"%{m['max_drawdown']:.2f}")
        c5.metric("Güncel Pozisyon", "HİSSEDE (AL)" if m["in_position"] else "NAKİTTE (BEKLE)")

        fig = make_subplots(
            rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
            row_heights=[0.65, 0.35],
            subplot_titles=(f"{ticker.replace('.IS', '')} Fiyat, EMA & Al/Sat Sinyalleri", "Portföy Büyümesi: Strateji vs Al-Tut (₺)")
        )

        fig.add_trace(go.Candlestick(
            x=res_df.index, open=res_df["Open"], high=res_df["High"],
            low=res_df["Low"], close=res_df["Close"], name="Fiyat"
        ), row=1, col=1)

        fig.add_trace(go.Scatter(
            x=res_df.index, y=res_df["EMA_Fast"], line=dict(color="#38bdf8", width=1.5), name=f"EMA {fast_ema}"
        ), row=1, col=1)

        fig.add_trace(go.Scatter(
            x=res_df.index, y=res_df["EMA_Slow"], line=dict(color="#f59e0b", width=1.5), name=f"EMA {slow_ema}"
        ), row=1, col=1)

        if buys:
            fig.add_trace(go.Scatter(
                x=[b[0] for b in buys], y=[b[1] * 0.98 for b in buys],
                mode="markers", marker=dict(symbol="triangle-up", size=13, color="#22c55e"),
                name="AL Sinyali"
            ), row=1, col=1)

        if sells:
            fig.add_trace(go.Scatter(
                x=[s[0] for s in sells], y=[s[1] * 1.02 for s in sells],
                mode="markers", marker=dict(symbol="triangle-down", size=13, color="#ef4444"),
                name="SAT Sinyali"
            ), row=1, col=1)

        fig.add_trace(go.Scatter(
            x=res_df.index, y=res_df["Equity"], line=dict(color="#22c55e", width=2.5), name="Strateji Bakiyesi (₺)"
        ), row=2, col=1)

        fig.add_trace(go.Scatter(
            x=res_df.index, y=res_df["BuyHold"], line=dict(color="#94a3b8", width=1.5, dash="dot"), name="Al-Tut Bakiyesi (₺)"
        ), row=2, col=1)

        fig.update_layout(
            template="plotly_dark", height=720, xaxis_rangeslider_visible=False,
            paper_bgcolor="#0b0f19", plot_bgcolor="#111827", margin=dict(l=20, r=20, t=40, b=20)
        )
        st.plotly_chart(fig, width="stretch")

        st.subheader("📋 Geçmiş İşlem Dökümü")
        if trades:
            st.dataframe(pd.DataFrame(trades), width="stretch")
        else:
            st.info("Seçilen parametrelerle bu aralıkta tamamlanmış bir al-sat işlemi oluşmadı.")

with tab2:
    st.header("🔍 Canlı BIST Sinyal Tarayıcı")
    scan_list = ALL_BIST if is_pro else ALL_BIST[:5]
    
    if not is_pro:
        st.warning("🔒 Ücretsiz planda sadece ilk 5 hisse taranır. 20 hissenin tamamını taramak için sol menüden Pro kodunu girin.")

    if st.button("🚀 BIST Listesini Şimdi Tara", type="primary"):
        scan_rows = []
        progress = st.progress(0)
        for idx, sym in enumerate(scan_list):
            df_s = fetch_bist_data(sym, period="6mo")
            if not df_s.empty and len(df_s) > slow_ema:
                df_s = calculate_indicators(df_s, fast_ema, slow_ema, rsi_period)
                last = df_s.iloc[-1]
                prev = df_s.iloc[-2]
                close_p = float(last["Close"])
                daily_chg = ((close_p - float(prev["Close"])) / float(prev["Close"])) * 100
                ema_f = float(last["EMA_Fast"])
                ema_s = float(last["EMA_Slow"])
                rsi_val = float(last["RSI"])

                if ema_f > ema_s and rsi_val < rsi_buy_max:
                    signal = "🟢 GÜÇLÜ AL"
                elif ema_f < ema_s or rsi_val > rsi_sell_min:
                    signal = "🔴 SAT / UZAK DUR"
                else:
                    signal = "🟡 NÖTR / BEKLE"

                scan_rows.append({
                    "Hisse": sym.replace(".IS", ""),
                    "Son Fiyat (₺)": round(close_p, 2),
                    "Günlük Değişim (%)": round(daily_chg, 2),
                    f"EMA {fast_ema}": round(ema_f, 2),
                    f"EMA {slow_ema}": round(ema_s, 2),
                    f"RSI ({rsi_period})": round(rsi_val, 1),
                    "Sinyal": signal
                })
            progress.progress((idx + 1) / len(scan_list))

        st.dataframe(pd.DataFrame(scan_rows), width="stretch")

with tab3:
    st.header("💻 Otomatik TradingView Pine Script v5 Kodu")
    if not is_pro:
        st.error("🔒 Pine Script v5 strateji dışa aktarma özelliği Pro üyelere özeldir.")
        st.markdown("Sol menüdeki **Pro Lisans Satın Al** butonundan kodunuzu alıp yapıştırdığınız anda optimize ettiğiniz ayarların TradingView kodu burada açılır.")
        st.link_button("👑 Hemen Pro Lisans Al", PAYMENT_LINK)
    else:
        st.success("✅ Pro üyelik aktif! Aşağıdaki kodu kopyalayıp TradingView Pine Editör'e yapıştırabilirsiniz.")
        pine_code = f"""//@version=5
strategy("BIST Alfa Strateji ({fast_ema}/{slow_ema} EMA + RSI)", overlay=true, initial_capital={initial_capital}, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value={commission_pct})

fastLen = input.int({fast_ema}, "Hızlı EMA")
slowLen = input.int({slow_ema}, "Yavaş EMA")
rsiLen  = input.int({rsi_period}, "RSI Periyodu")
rsiBuyMax = input.int({rsi_buy_max}, "Alış Maksimum RSI")
rsiSellMin = input.int({rsi_sell_min}, "Satış RSI Eşiği")

emaFast = ta.ema(close, fastLen)
emaSlow = ta.ema(close, slowLen)
rsiVal  = ta.rsi(close, rsiLen)

plot(emaFast, "Hızlı EMA", color=color.aqua, linewidth=2)
plot(emaSlow, "Yavaş EMA", color=color.orange, linewidth=2)

longCondition  = emaFast > emaSlow and rsiVal < rsiBuyMax
closeCondition = emaFast < emaSlow or rsiVal > rsiSellMin

if (longCondition)
    strategy.entry("AL", strategy.long)

if (closeCondition)
    strategy.close("AL", comment="SAT")
"""
        st.code(pine_code, language="pine")
