import numpy as np
import matplotlib.pyplot as plt
import os
import pandas as pd
from pathlib import Path

def data_combine(code_name: str):
    project_root = Path(__file__).parent.parent
    file_dir = project_root / 'data' / 'raw' / 'qual_stra_halfy'
    files = sorted([f for f in os.listdir(file_dir) 
                    if f.startswith(code_name) and 'ret' in f and any(f"part{i}" in f for i in range(1, 6))],
                   key=lambda x: int(x.split('part')[1].split('.')[0]) if 'part' in x else 99)
    df_list = []
    for f in files:
        df = pd.read_csv(file_dir / f)
        df_list.append(df)
    if df_list:
        df_all = pd.concat(df_list, ignore_index=True)
    else:
        df_all = pd.DataFrame()  # 若无文件则返回空df
    return df_all

# calculate metrics
from scipy.stats import linregress

def calculate_metrics(code_name: str):
    project_root = Path(__file__).parent.parent
    file_dir = project_root / 'data' / 'raw' / 'qual_stra_halfy'
    file_name = f'{code_name}_qual_halfy_ret.csv'
    df = pd.read_csv(file_dir / file_name)
    # 确保有足够数据
    if df.empty or df.shape[0] < 2:
        return {code_name: '数据不足'}

    # 每年交易日
    annual_trading_days = 252

    # === 累计收益率
    cumulative_return = df['algorithm_period_return'].iloc[-1]

    # === 年化收益率（用累计收益换算）
    total_days = df.shape[0]
    ann_return = (1 + cumulative_return) ** (annual_trading_days / total_days) - 1

    # === 年化波动率
    volatility = np.std(df['returns']) * np.sqrt(annual_trading_days)

    # === Sharpe Ratio（假设无风险利率为 0）
    sharpe_ratio = ann_return / volatility if volatility != 0 else np.nan

    # === 基准年化收益率
    base_daily = df['benchmark_returns']
    base_cum = (1 + base_daily).prod() - 1
    base_ann_return = (1 + base_cum) ** (annual_trading_days / total_days) - 1

    # === 信息比率 IR（主动收益 / 主动风险）
    active_ret = df['returns'] - df['benchmark_returns']
    # 年化主动收益 = mean(e_t) * N
    mean_excess_ret = active_ret.mean()
    annual_excess_ret = mean_excess_ret * annual_trading_days
    # 年化跟踪误差 = std(e_t, ddof=1) * sqrt(N)
    tracking_error = active_ret.std(ddof=1) * np.sqrt(annual_trading_days)
    # 信息比率 IR = 年化主动收益 / 年化跟踪误差
    ir = annual_excess_ret / tracking_error

    # === 最大回撤（基于策略净值）
    nav = (1 + df['returns']).cumprod()
    max_drawdown = ((nav.cummax() - nav) / nav.cummax()).max()

    # === alpha 和 beta（线性回归）
    slope, intercept, r_value, p_value, std_err = linregress(df['benchmark_returns'], df['returns'])
    beta = slope
    alpha = intercept * annual_trading_days

    # === 与质量指数的相关性
    corr_qual = df[['returns', 'qual_bench_ret']].corr().iloc[0, 1]

    # === 返回结果
    statis_dict = {
        code_name: {
            '累计收益率': cumulative_return,
            '年化收益率': ann_return,
            '基准累计收益率': base_cum,
            '年化波动率': volatility,
            'Sharpe比率': sharpe_ratio,
            #'信息比率': ir,
            '最大回撤': max_drawdown,
            'Alpha': alpha,
            'Beta': beta,
            '质量指数相关性': corr_qual
        }
    }

    return statis_dict


import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

def draw_line_chart(code_name: str):
    # 项目路径设置
    project_root = Path(__file__).parent.parent
    file_dir = project_root / 'data' / 'raw' / 'qual_stra_halfy'
    output_dir = project_root / 'outputs' / 'figs'
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 文件读取
    file_name = f'{code_name}_qual_halfy_ret.csv'
    df = pd.read_csv(file_dir / file_name)

    # 确保按时间顺序排序
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values(by='date')

    # 计算累计收益
    df['strategy_cumret'] = (1 + df['returns']).cumprod()
    df['benchmark_cumret'] = (1 + df['benchmark_returns']).cumprod()
    df['qualbench_cumret'] = (1 + df['qual_bench_ret']).cumprod()

    # 设置中文字体
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    # 绘图
    plt.figure(figsize=(10, 6))
    plt.plot(df['date'], df['strategy_cumret'], label='策略累计收益', linewidth=2)
    plt.plot(df['date'], df['benchmark_cumret'], label='基准累计收益', linewidth=2)
    plt.plot(df['date'], df['qualbench_cumret'], label='质量基准累计收益', linewidth=2, linestyle='--')

    plt.title(f"{code_name} 策略 vs 基准累计收益率", fontsize=14)
    plt.xlabel("日期")
    plt.ylabel("累计收益率")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    # 保存图像和数据
    fig_path = output_dir / f'{code_name}_cumreturn_plot.png'
    csv_path = output_dir / f'{code_name}_cumreturn_data.csv'
    plt.savefig(fig_path, dpi=300)
    plt.close()

    df_out = df[['date', 'strategy_cumret', 'benchmark_cumret', 'qualbench_cumret']]
    df_out.to_csv(csv_path, index=False)

    print(f'图像已保存到：{fig_path}')
    print(f'数据已保存到：{csv_path}')
