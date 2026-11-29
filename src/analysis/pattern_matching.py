import pandas as pd
import numpy as np
import os
import sys
import io
import matplotlib.pyplot as plt
from sklearn.preprocessing import MinMaxScaler
import base64

# Thu vien quan trong de so sanh hinh thai chuoi thoi gian
try:
    from tslearn.metrics import dtw
except ImportError:
    # Neu thieu thu vien, ham show se bao loi cho nguoi dung
    pass

# --- DUONG DAN TU DONG ---
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
DATA_FILE = os.path.join(BASE_DIR, "Data", "crypto_full_data.csv")

def show_figure_inline(fig):
    import streamlit as st
    
    try:
        with io.BytesIO() as buffer:
            fig.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            encoded = base64.b64encode(buffer.getvalue()).decode('ascii')
        st.image(f"data:image/png;base64,{encoded}")
    finally:
        plt.close(fig)
        
def normalize_segment(segment):
    if len(segment) < 2: return segment
    scaler = MinMaxScaler()
    return scaler.fit_transform(segment)

def find_similar_patterns(df, coin_id, window_size=3, k=3):
    # Loc du lieu cho dong coin cu the
    df_coin = df[df["id"] == coin_id].sort_values("time_collected").copy()
    df_coin = df_coin.dropna(subset=["current_price_usd", "market_cap"])

    if len(df_coin) < (window_size + 2):
        return [], None

    data = df_coin[["current_price_usd", "market_cap"]].values
    
    # Lay doan du lieu hien tai (cuoi cung)
    current_segment_raw = data[-window_size:]
    current_segment = normalize_segment(current_segment_raw)
    
    matches = []
    # Quet du lieu qua khu
    for i in range(0, len(data) - window_size - 1):
        past_segment_raw = data[i : i + window_size]
        past_segment = normalize_segment(past_segment_raw)
        
        # Tinh khoang cach DTW (cang nho cang giong)
        try:
            dist = dtw(current_segment, past_segment)
        except:
            continue

        # Xem bien dong gia ngay sau doan qua khu do
        future_price = data[i + window_size, 0]
        base_price = data[i + window_size - 1, 0]
        future_return = (future_price - base_price) / (base_price + 1e-9)
        direction = "Up" if future_return > 0 else "Down"

        matches.append({
            "match_start_idx": i,
            "distance": dist,
            "future_return": future_return,
            "future_direction": direction,
            "past_segment": past_segment
        })

    # Sap xep theo do tuong dong (distance nho nhat)
    matches = sorted(matches, key=lambda x: x["distance"])
    return matches[:k], current_segment

def plot_pattern_comparison(coin_id, matches, current_segment, is_streamlit=False):
    fig = plt.figure(figsize=(12, 6))
    # Ve doan hien tai
    plt.plot(current_segment[:, 0], label="Hiện tại (Gia)", color='black', linewidth=4)
    
    # Ve cac doan qua khu tuong dong de so sanh
    for i, m in enumerate(matches):
        plt.plot(m['past_segment'][:, 0], linestyle='--', 
                label=f"Mẫu {i+1} (DTW={m['distance']:.2f}, Sau so sánh: {m['future_direction']})")

    plt.title(f"Phân tích hình thái giá (DTW Matching): {coin_id}", fontsize=14, fontweight='bold')
    plt.xlabel("Buộc thời gian")
    plt.ylabel("Giá chuẩn hóa (0-1)")
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    if is_streamlit:
        import streamlit as st
        show_figure_inline(fig)
    else:
        plt.show()

# --- HAM NAY DE APP.PY GOI ---
def show(df):
    import streamlit as st
    st.write("### Nhận dạng hình thái (Pattern Matching)")
    
    # Kiem tra thu vien
    try:
        from tslearn.metrics import dtw
    except ImportError:
        st.error("Thiếu thư viện 'tslearn'. Hay cài đặt bằng lệnh: pip install tslearn")
        return

    # Chon coin de soi mau hinh
    coins = df['id'].unique()
    selected_coin = st.selectbox("Chọn Coin để phân tích hình thái:", coins)
    
    w_size = st.slider("Độ dài của mẫu (Window Size):", 3, 10, 3)
    
    results, current_seg = find_similar_patterns(df, selected_coin, window_size=w_size)
    
    if results and current_seg is not None:
        st.info(f"Tìm thấy {len(results)} đoạn trong quá khứ có hình thái giá giống với hiện tại.")
        
        # Ve bieu do so sanh
        plot_pattern_analysis = plot_pattern_comparison(selected_coin, results, current_seg, is_streamlit=True)
        
        # Bang du lieu du bao dua tren lich su
        st.write("#### Kết quả từ quá khứ:")
        res_df = pd.DataFrame(results)[["distance", "future_direction", "future_return"]]
        res_df["future_return"] = res_df["future_return"].apply(lambda x: f"{x:.2%}")
        st.table(res_df)
    else:
        st.warning(f"Không đủ dữ liệu để so sánh mẫu hình cho {selected_coin}. ần ít nhất {w_size*2} dòng dữ liệu.")

# --- CHAY RIENG (TERMINAL) ---
if __name__ == "__main__":
    if os.path.exists(DATA_FILE):
        df_raw = pd.read_csv(DATA_FILE)
        res, seg = find_similar_patterns(df_raw, "bitcoin", window_size=3)
        if res:
            plot_pattern_comparison("bitcoin", res, seg, is_streamlit=False)
        else:
            print("Không đủ dữ liệu mẫu.")