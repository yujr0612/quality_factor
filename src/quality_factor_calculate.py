import pandas as pd
import numpy as np
from pathlib import Path
from scipy import stats
import re


def remove_outliers_modified_z(series, lower=0.001, upper=0.999):
    """
    把最小和最大的0.1%设为NaN
    """
    q_low = series.quantile(lower)
    q_high = series.quantile(upper)
    return series.where((series >= q_low) & (series <= q_high))


def winsorize_series(s, lower=0.001, upper=0.999):
    """
    对单个序列做分位数截断（winsorize）
    只对非空值生效，NaN 保留
    """
    q_low = s.quantile(lower)
    q_high = s.quantile(upper)
    return s.clip(lower=q_low, upper=q_high)


def process_profitability_factor(data_path=None):
    """
    处理盈利能力因子：
    - ROE（加权，公布值）
    - ROA

    输出：
    - 各指标横截面 Z-score（winsorize 后）
    - 每个时间节点三指标 Z-score 的均值（三项必须齐全）
    """

    # 1. 路径与数据读取
    if data_path is None:
        project_root = Path(__file__).parent.parent
        data_path = project_root / 'data' / 'raw' / '全部A股_盈利能力.xlsx'

    df = pd.read_excel(data_path)

    # 前两列：证券代码、证券名称
    id_cols = df.columns[:2].tolist()
    factor_cols = df.columns[2:]

    # 2. 百分比 → 数值（% → 小数）
    df[factor_cols] = df[factor_cols] / 100.0

    # 3. 计算横截面 Z-score（winsorize → mean/std）
    zscore_df = df[id_cols].copy()

    for col in factor_cols:
        series = df[col]

        # —— ① 去掉异常值
        series_w = remove_outliers_modified_z(series)
        #series_w = winsorize_series(series, lower=0.01, upper=0.99)

        mean = series_w.mean(skipna=True)
        std = series_w.std(skipna=True)

        if std == 0 or np.isnan(std):
            zscore_df[col + '_z'] = np.nan
        else:
            zscore_df[col + '_z'] = (series_w - mean) / std

    # 4. 按时间节点计算盈利能力均值
    time_points = sorted(
        set(col.split('_')[-1] for col in factor_cols)
    )

    for t in time_points:
        roe_col = f'净资产收益率ROE(加权,公布值)_{t}_z'
        roa_col = f'总资产净利率ROA_{t}_z'

        cols_exist = [
            c for c in [roe_col, roa_col]
            if c in zscore_df.columns
        ]

        zscore_df[f'盈利能力均值_{t}'] = zscore_df[cols_exist].apply(
            lambda row: row.mean() if row.count() == 2 else np.nan,
            axis=1
        )

    return zscore_df


def save_df_to_excel(df, save_path, encoding='utf-8-sig'):
    """
    将DataFrame直接保存为指定路径的CSV文件

    参数:
        df (pd.DataFrame): 要保存的数据
        save_path (str or Path): 保存的路径，如 'output/result.csv'
        encoding (str): 文件编码，默认 'utf-8-sig' 以兼容Excel
    """
    # 确保父目录存在
    save_path = Path(save_path)
    save_path.parent.mkdir(parents=True, exist_ok=True)

    # 强制将扩展名改成.csv
    csv_path = save_path.with_suffix('.csv')
    print(f"正在保存数据到 {csv_path} ...")
    print(f"数据形状: {df.shape}")

    df.to_csv(csv_path, index=False, encoding=encoding)
    print(f"CSV保存成功！文件大小: {csv_path.stat().st_size / 1024 / 1024:.2f} MB")


def process_profit_realibility_factor(data_path=None):
    """
    处理盈利质量因子：
    盈利质量 = (过去一年经营现金流 - 过去一年营业利润) / 当前期总资产

    - 年报：使用当前期数据
    - 中报：用 T 中报 + (T-1 年报 - T-1 中报)

    返回：
    - 证券代码、证券名称
    - 盈利质量_时间点（22列）
    - 盈利质量_z_时间点（22列，winsorize + z-score）
    """

    # 1. 读取数据
    if data_path is None:
        project_root = Path(__file__).parent.parent
        data_path = project_root / 'data' / 'raw' / '全部A股_盈利质量.xlsx'

    df = pd.read_excel(data_path)
    id_cols = df.columns[:2].tolist()

    # 2. 基础字段名
    cash_col = '经营活动产生的现金流量净额'
    profit_col = '营业利润'
    asset_col = '资产总计'

    # 3. 获取时间点（2015中报 ~ 2025年报）
    time_points = sorted(
        set(
            c.split('_')[-1]
            for c in df.columns
            if '_' in c and c.split('_')[0] in [cash_col, profit_col, asset_col]
        )
    )

    # 4. 构建结果表
    result = df[id_cols].copy()

    # 5. 逐时间点计算盈利质量
    for t in time_points:
        is_annual = '年报' in t

        t_col_cash = f'{cash_col}_{t}'
        t_col_profit = f'{profit_col}_{t}'
        t_col_asset = f'{asset_col}_{t}'

        # —— 过去一年现金流 & 营业利润
        if is_annual:
            cash_year = df[t_col_cash]
            profit_year = df[t_col_profit]
        else:
            try:
                year_prev = str(int(t[:4]) - 1)
                t_prev_annual = f'{year_prev}年报'
                t_prev_mid = f'{year_prev}中报'

                cash_year = df[t_col_cash] + (
                    df[f'{cash_col}_{t_prev_annual}'] - df[f'{cash_col}_{t_prev_mid}']
                )
                profit_year = df[t_col_profit] + (
                    df[f'{profit_col}_{t_prev_annual}'] - df[f'{profit_col}_{t_prev_mid}']
                )
            except KeyError:
                cash_year = pd.Series(np.nan, index=df.index)
                profit_year = pd.Series(np.nan, index=df.index)

        # —— 当前期资产
        asset = df[t_col_asset] if t_col_asset in df.columns else pd.Series(np.nan, index=df.index)

        # —— 盈利质量（原始值）
        cond = cash_year.notna() & profit_year.notna() & asset.notna() & (asset != 0)
        quality = (cash_year - profit_year) / asset
        quality[~cond] = np.nan

        result[f'盈利质量_{t}'] = quality

    # 6. 对每个时间点计算 z-score
    for t in time_points:
        col = f'盈利质量_{t}'
        series = result[col]

        # 去掉异常值
        series_w = remove_outliers_modified_z(series)

        mean = series_w.mean(skipna=True)
        std = series_w.std(skipna=True)

        if std == 0 or np.isnan(std):
            result[f'盈利质量_{t}_z'] = np.nan
        else:
            result[f'盈利质量_{t}_z'] = (series_w - mean) / std

    return result


def process_profit_stability_factor(data_path=None):
    """
    计算盈利稳定性指标（ROE和EPS同比增长率的滚动标准差 + z-score + 均值因子）
    """

    # === 路径读取 ===
    if data_path is None:
        project_root = Path(__file__).parent.parent
        data_path_eps = project_root / 'data' / 'raw' / '全部A股_EPS增长率.xlsx'
        data_path_roe = project_root / 'data' / 'raw' / '全部A股_单季度ROE.xlsx'
    else:
        data_path_eps = data_path['eps']
        data_path_roe = data_path['roe']

    df_eps = pd.read_excel(data_path_eps)
    df_roe = pd.read_excel(data_path_roe)
    id_cols = df_roe.columns[:2].tolist()

    # === 百分号 → 小数 ===
    df_eps.iloc[:, 2:] = df_eps.iloc[:, 2:] / 100
    df_roe.iloc[:, 2:] = df_roe.iloc[:, 2:] / 100

    # === 所有时间点（季度名） ===
    all_quarters = [col.split('_')[-1] for col in df_roe.columns[2:]]
    all_quarters_sorted = sorted(set(all_quarters), key=lambda x: (int(x[:4]), x[-3:]))

    # === 目标时间点（2015Q2 ~ 2025Q4，仅二、四季度）===
    valid_suffixes = ['第二季度', '第四季度']
    target_quarters = [
        q for q in all_quarters_sorted
        if int(q[:4]) >= 2015 and int(q[:4]) <= 2025 and q[-4:] in valid_suffixes
    ]

    # === 返回结果初始化 ===
    result = df_roe[id_cols].copy()

    # === 存储 z-score 临时用 ===
    df_zscore_roe = pd.DataFrame()
    df_zscore_eps = pd.DataFrame()

    # === 通用处理函数 ===
    def process_stability(df, var_prefix, name_prefix, zscore_store):
        for tq in target_quarters:
            idx = all_quarters_sorted.index(tq)
            if idx < 11:
                continue

            prev_12 = all_quarters_sorted[idx - 11: idx + 1]
            cols = [f"{var_prefix}_{q}" for q in prev_12 if f"{var_prefix}_{q}" in df.columns]

            def calc_std(row):
                series = row[cols]
                q_low = series.quantile(0.001)
                q_high = series.quantile(0.999)
                clean = series.where((series >= q_low) & (series <= q_high))
                return (1/clean.std()) if clean.count() >= 6 else np.nan

            std_col = f"{name_prefix}标准差_{tq}"
            result[std_col] = df.apply(calc_std, axis=1)

            # ===== 横截面 z-score（剔除异常后）=====
            series = result[std_col]
            s_w = series.copy()
            q1 = s_w.quantile(0.001)
            q2 = s_w.quantile(0.999)
            s_w = s_w.where((s_w >= q1) & (s_w <= q2))

            mean = s_w.mean(skipna=True)
            std = s_w.std(skipna=True)
            if std == 0 or pd.isna(std):
                z_col = pd.Series(np.nan, index=s_w.index)
            else:
                z_col = (s_w - mean) / std

            zscore_store[f"{name_prefix}标准差_{tq}_z"] = z_col

    # === 分别处理 ROE 和 EPS ===
    process_stability(df_roe, '净资产收益率ROE', 'ROE', df_zscore_roe)
    process_stability(df_eps, '每股收益EPS同比增长率', 'EPS', df_zscore_eps)

    # === 拼接 z-score ===
    result = pd.concat([result, df_zscore_roe, df_zscore_eps], axis=1)

    # === 计算“盈利稳定性均值”：两个 z-score 均非空才能平均 ===
    for tq in target_quarters:
        col1 = f"ROE标准差_{tq}_z"
        col2 = f"EPS标准差_{tq}_z"
        if col1 in result.columns and col2 in result.columns:
            result[f"盈利稳定性均值_{tq}"] = result[[col1, col2]].apply(
                lambda row: row.mean() if row.notna().sum() == 2 else np.nan,
                axis=1
            )

    return result


def process_capital_structure_factor(data_path=None):
    """
    处理资本结构因子：
    - 对每个时间点计算：
        1. 负债净值比率（单位 %，先转小数） → 倒数后 z-score
        2. 现金流量债务比 → z-score
        3. 取两项 z-score 平均，得出资本结构得分
    - 所有计算前剔除横截面 0.1%–99.9% 的极端值
    - 仅当两项 z-score 都非 NaN 才计算均值
    """

    # === 1. 数据读取 ===
    if data_path is None:
        project_root = Path(__file__).parent.parent
        data_path = project_root / 'data' / 'raw' / '全部A股_资本结构.xlsx'

    df = pd.read_excel(data_path)
    id_cols = df.columns[:2].tolist()

    result = df[id_cols].copy()

    # === 2. 提取时间点列表 ===
    all_cols = df.columns[2:]
    time_points = sorted(set(c.split('_')[-1] for c in all_cols))

    # === 3. 循环处理每一期 ===
    for t in time_points:
        col_lev = f'负债净值比率_{t}'
        col_cfd = f'现金流量债务比_{t}'

        if col_lev not in df.columns or col_cfd not in df.columns:
            continue

        # === 获取原始数据 ===
        series_lev = df[col_lev] / 100  # 转为小数
        series_cfd = df[col_cfd]

        # === 剔除极端值（横截面） ===
        def winsorize(s):
            q_low = s.quantile(0.001)
            q_high = s.quantile(0.999)
            return s.where((s >= q_low) & (s <= q_high))

        lev_w = winsorize(series_lev)
        cfd_w = winsorize(series_cfd)

        # === 倒数后计算 z-score（负债净值比率） ===
        inv_lev = 1 / lev_w.replace(0, np.nan)  # 防止除0

        if inv_lev.count() >= 2:
            mean_inv = inv_lev.mean()
            std_inv = inv_lev.std()
            z_inv_lev = (inv_lev - mean_inv) / std_inv if std_inv != 0 else pd.Series(np.nan, index=inv_lev.index)
        else:
            z_inv_lev = pd.Series(np.nan, index=inv_lev.index)

        # === z-score（现金流量债务比） ===
        if cfd_w.count() >= 2:
            mean_cfd = cfd_w.mean()
            std_cfd = cfd_w.std()
            z_cfd = (cfd_w - mean_cfd) / std_cfd if std_cfd != 0 else pd.Series(np.nan, index=cfd_w.index)
        else:
            z_cfd = pd.Series(np.nan, index=cfd_w.index)

        # === 合成资本结构均值 ===
        combined = pd.concat([z_inv_lev, z_cfd], axis=1)
        combined.columns = ['z_inv_lev', 'z_cfd']
        z_mean = combined.apply(lambda row: row.mean() if row.notna().sum() == 2 else np.nan, axis=1)

        # === 命名并写入结果 ===
        result[f'负债净值比率倒数_{t}_z'] = z_inv_lev
        result[f'现金流量债务比_{t}_z'] = z_cfd
        result[f'资本结构_{t}'] = z_mean

    return result



def process_all_quality_factor():
    """
    合并四类质量因子，并计算综合质量得分
    仅使用 2015–2025 年（中报、年报）共 22 个时间点
    """

    project_root = Path(__file__).parent.parent

    # ==== 1. 读取数据 ====
    df_profit = pd.read_csv(project_root / 'data' / 'processed' / 'profitability_factor_result.csv')
    df_real = pd.read_csv(project_root / 'data' / 'processed' / 'profit_realibility_factor_result.csv')
    df_stab = pd.read_csv(project_root / 'data' / 'processed' / 'profit_stability_factor_result.csv')
    df_cap = pd.read_csv(project_root / 'data' / 'processed' / 'capital_structure_factor_result.csv')

    id_cols = df_profit.columns[:2].tolist()

    # ==== 2. 合法时间点（只取 2015–2025）====
    valid_years = list(range(2015, 2026))
    valid_timepoints = []
    for y in valid_years:
        valid_timepoints.append(f"{y}中报")
        valid_timepoints.append(f"{y}年报")

    # ==== 3. 盈利能力 ====
    prof_cols = [f"盈利能力均值_{t}" for t in valid_timepoints if f"盈利能力均值_{t}" in df_profit.columns]
    df_profit = df_profit[id_cols + prof_cols].rename(
        columns={c: c.replace("盈利能力均值_", "盈利能力_") for c in prof_cols}
    )

    # ==== 4. 盈利质量 ====
    real_cols = [f"盈利质量_{t}_z" for t in valid_timepoints if f"盈利质量_{t}_z" in df_real.columns]
    df_real = df_real[id_cols + real_cols].rename(
        columns={c: c.replace("_z", "") for c in real_cols}
    )

    # ==== 5. 盈利稳定性（季度 → 中报 / 年报）====
    stab_cols = []
    rename_stab = {}
    for y in valid_years:
        q2 = f"盈利稳定性均值_{y}第二季度"
        q4 = f"盈利稳定性均值_{y}第四季度"
        if q2 in df_stab.columns:
            stab_cols.append(q2)
            rename_stab[q2] = f"盈利稳定性_{y}中报"
        if q4 in df_stab.columns:
            stab_cols.append(q4)
            rename_stab[q4] = f"盈利稳定性_{y}年报"

    df_stab = df_stab[id_cols + stab_cols].rename(columns=rename_stab)

    # ==== 6. 资本结构 ====
    cap_cols = [f"资本结构_{t}" for t in valid_timepoints if f"资本结构_{t}" in df_cap.columns]
    df_cap = df_cap[id_cols + cap_cols]

    # ==== 7. 合并 ====
    df_all = (
        df_profit
        .merge(df_real, on=id_cols, how="outer")
        .merge(df_stab, on=id_cols, how="outer")
        .merge(df_cap, on=id_cols, how="outer")
    )

    # ==== 8. 计算综合质量得分 ====
    for t in valid_timepoints:
        cols = [
            f"盈利能力_{t}",
            f"盈利质量_{t}",
            f"盈利稳定性_{t}",
            f"资本结构_{t}",
        ]
        out_col = f"综合质量得分_{t}"

        if all(c in df_all.columns for c in cols):
            df_all[out_col] = df_all[cols].apply(
                lambda r: 0.4*r[cols[0]] + 0.3*r[cols[1]] + 0.15*r[cols[2]] + 0.15*r[cols[3]]
                if r.notna().all() else pd.NA,
                axis=1
            )

    return df_all

import seaborn as sns
import matplotlib.pyplot as plt
import os

def factor_correlation_analysis(data_path=None):
    # === 设置中文字体 ===
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False

    # === 路径设置 ===
    if data_path is None:
        # 假设在当前脚本目录下运行，请根据实际调整
        project_root = Path(__file__).parent.parent if '__file__' in locals() else Path.cwd()
        data_path = project_root / 'data' / 'processed' / 'all_quality_factor_result.csv'
        output_path = project_root / 'outputs'
    else:
        data_path = Path(data_path)
        output_path = data_path.parent.parent / 'outputs'

    os.makedirs(output_path, exist_ok=True)

    # === 读取数据 ===
    df = pd.read_csv(data_path)
    
    # === 提取所有时间点 ===
    time_points = sorted(list(set(col.split("_")[-1] for col in df.columns if "综合质量得分_" in col)))

    all_data = []
    # 定义原始因子名称（不带时间）
    base_factor_names = ["盈利能力", "盈利质量", "盈利稳定性", "资本结构", "综合质量得分"]

    # === 1. 逐时间点分析 ===
    for t in time_points:
        cols = [f"{name}_{t}" for name in base_factor_names]
        if not set(cols).issubset(df.columns):
            continue

        df_t = df[cols].dropna()
        if df_t.empty:
            continue

        # 为了合并，这里需要重命名去掉后缀
        df_t_renamed = df_t.rename(columns={f"{name}_{t}": name for name in base_factor_names})
        
        # 相关性矩阵
        corr = df_t_renamed.corr()
        corr.to_csv(output_path / f"corr_{t}.csv", float_format="%.4f")

        # 画热力图 (调用自定义函数)
        draw_custom_heatmap(corr, f"质量因子相关性热力图：{t}", output_path / f"heatmap_{t}.png")

        # 收集数据用于整体分析
        all_data.append(df_t_renamed)

    # === 2. 合并所有时间点后的整体相关性 ===
    if all_data:
        # 合并后列名统一，不再有 NaN 导致被删光的问题
        df_all = pd.concat(all_data, ignore_index=True).dropna()

        if not df_all.empty:
            corr_all = df_all.corr()
            corr_all.to_csv(output_path / "corr_all.csv", float_format="%.4f")
            
            # 画整体热力图
            draw_custom_heatmap(corr_all, "质量因子整体相关性热力图", output_path / "heatmap_all.png")
        else:
            print("警告：合并后的数据为空，无法生成整体热力图。")

def draw_custom_heatmap(corr_matrix, title, save_path):
    """
    改进版：解决文字截断、标签重叠问题
    """
    # 1. 动态设置画布大小 (因子越多，画布适当加大)
    num_factors = len(corr_matrix)
    fig_width = max(8, num_factors * 1.5)
    fig_height = max(7, num_factors * 1.2)
    
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))

    # 2. 处理标签过长问题：将较长的中文标签进行“换行”处理（可选）
    labels = [label.replace('稳定性', '稳定\n性') if len(label) > 4 else label 
              for label in corr_matrix.columns]

    # 3. 绘制热力图本体
    sns.heatmap(corr_matrix, 
                annot=False, 
                cmap='coolwarm', 
                center=0, 
                square=True, 
                cbar_kws={"shrink": 0.8}, 
                linewidths=0.8,
                linecolor='white',
                ax=ax)
    
    # 4. 手动在格子里写数字
    for i in range(len(corr_matrix)):
        for j in range(len(corr_matrix.columns)):
            val = corr_matrix.iloc[i, j]
            # 根据背景深浅自动切换字体颜色 (相关性极高或极低时用白色，中间用黑色)
            text_color = "white" if abs(val) > 0.7 else "black"
            ax.text(j + 0.5, i + 0.5, f"{val:.2f}", 
                    ha='center', va='center', 
                    color=text_color, 
                    fontsize=11, 
                    fontweight='semibold')

    # 5. 优化坐标轴标签
    ax.set_xticklabels(labels, rotation=45, ha='right', fontsize=11)
    ax.set_yticklabels(labels, rotation=0, fontsize=11)

    # 6. 设置标题并增加间距
    plt.title(title, fontsize=15, pad=25)

    # 7. 关键：解决截断问题的双重保险
    # 保险一：手动调整子图边距
    plt.subplots_adjust(left=0.15, right=0.95, top=0.9, bottom=0.2)
    
    # 保险二：保存时使用 bbox_inches='tight'
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.close()



