import pandas as pd
from pathlib import Path

def merge_components():
    """
    合并各指数成分权重到主因子结果中，特殊处理中证全指为成分+权重字段
    """
    project_root = Path(__file__).parent.parent

    # === 1. 加载主表 ===
    df_main = pd.read_csv(project_root / 'data' / 'processed' / 'all_quality_factor_result.csv')

    # === 2. 定义指数文件路径 ===
    index_files = {
        '中证500': project_root / 'data' / 'raw' / '中证500成分权重.xlsx',
        '中证800': project_root / 'data' / 'raw' / '中证800成分权重.xlsx',
        '中证1000': project_root / 'data' / 'raw' / '中证1000成分权重.xlsx',
        '沪深300': project_root / 'data' / 'raw' / '沪深300成分权重.xlsx',
    }

    # === 3. 合并四个宽表指数 ===
    for name, path in index_files.items():
        df_index = pd.read_excel(path)
        df_index = df_index.rename(columns={df_index.columns[0]: '证券代码'})  # 统一命名
        df_main = df_main.merge(df_index.drop(columns=[df_index.columns[1]]), on='证券代码', how='left')

    # === 4. 定义中证全指的时间节点（2015年报~2025年报，中报+年报）===
    years = list(range(2015, 2026))
    seasons = ['中报', '年报']
    time_points = [f'{year}{season}' for year in years for season in seasons]
    time_points.remove('2015中报')  # 去掉2015年中报

    # === 5. 加载中证全指（长表）===
    df_zzqz = pd.read_csv(project_root / 'data' / 'raw' / '中证全指成分权重.csv')
    df_zzqz = df_zzqz.rename(columns={'code': '证券代码', 'date': '时间点'})  # 保证字段一致

    # === 6. 遍历时间点，对 df_main 添加两个字段（成分/权重）===
    for tp in time_points:
        col_flag = f'指数成分_{tp}_中证全指'
        col_weight = f'指数权重_{tp}_中证全指'

        # 先筛出当前时间点的中证全指成分数据
        sub = df_zzqz[df_zzqz['时间点'] == tp][['证券代码', 'weight']].copy()
        sub[col_flag] = '是'
        sub[col_weight] = sub['weight']
        sub = sub.drop(columns='weight')

        # 合并：若不在该时间点中，则为“否”和NaN
        df_main = df_main.merge(sub, on='证券代码', how='left')
        df_main[col_flag] = df_main[col_flag].fillna('否')

    # === 7. 剔除所有指数成分都为“否”或所有指数权重都为NaN的行（全指数范围） ===
    all_flag_cols = [col for col in df_main.columns if col.startswith('指数成分_')]
    all_weight_cols = [col for col in df_main.columns if col.startswith('指数权重_')]

    # 条件一：所有成分标记都是“否”
    all_flag_false = df_main[all_flag_cols].eq('否').all(axis=1)

    # 条件二：所有权重字段都是NaN
    all_weight_na = df_main[all_weight_cols].isna().all(axis=1)

    # 只要满足任意一个条件，就剔除（取反保留）
    df_main = df_main[~(all_flag_false | all_weight_na)]

    return df_main

    # 查询组合函数


from typing import Union, List


def query_index_portfolio(
    df: pd.DataFrame,
    index_name: str,
    time_point: str,
    group_numbers: Union[int, List[int]],
    sort_factor: str
) -> pd.DataFrame:
    """
    查询指数成分中的指定因子排序组合（用下一报告期的权重列）
    
    参数：
        df: 已加载的 merged_components DataFrame
        index_name: 指数名称，例如 '中证500'
        time_point: 当前报告期，如 '2023中报'
        group_numbers: 指定组别，如 3 或 [1,2,3]
        sort_factor: 排序因子名称，如 '综合质量得分'
    
    返回：
        含选中证券的 DataFrame，包含指数成分、因子值、权重、组别
    """

    # === 1. 定义有序时间点列表 ===
    years = list(range(2015, 2026))
    seasons = ['年报', '中报']
    time_points_all = []

    for y in years:
        time_points_all.append(f'{y}中报')
        time_points_all.append(f'{y}年报')
        

    # === 2. 找到当前 time_point 的下一时点，用作调仓权重 ===
    try:
        i = time_points_all.index(time_point)
        next_tp = time_points_all[i + 1]
    except (ValueError, IndexError):
        raise ValueError(f"时间点 {time_point} 无法找到对应的下一报告期")

    # === 3. 容错处理 group_numbers ===
    if isinstance(group_numbers, int):
        group_numbers = [group_numbers]

    # === 4. 构造列名 ===
    col_flag = f'指数成分_{next_tp}_{index_name}'
    col_factor = f'{sort_factor}_{time_point}'
    col_weight = f'指数权重_{next_tp}_{index_name}'  # 用下一期调仓的权重
    col_group = f'{index_name}_{next_tp}_{sort_factor}_组别'

    # === 5. 筛选成分、非空因子值、非空调仓权重 ===
    df_filtered = df[
        (df[col_flag] == '是') &
        (df[col_factor].notna()) &
        (df[col_weight].notna())
    ].copy()

    if df_filtered.empty:
        print(f"筛选后为空，请检查参数：{time_point}, {index_name}")
        return pd.DataFrame(columns=['证券代码', '证券名称', col_flag, col_weight, col_factor, col_group])

    # === 6. 排序 & 分组 ===
    df_filtered[col_group] = pd.qcut(
        df_filtered[col_factor].rank(method='first', ascending=False),
        q=10,
        labels=range(1, 11)
    ).astype(int)

    # === 7. 筛选目标组别 ===
    df_selected = df_filtered[df_filtered[col_group].isin(group_numbers)].copy()

    # === 8. 返回所需列 ===
    return df_selected[['证券代码', '证券名称', col_flag, col_weight, col_factor, col_group]]


def query_index_top_n(
    df: pd.DataFrame,
    index_name: str,
    time_point: str,
    top_n: int,
    sort_factor: str
) -> pd.DataFrame:
    """
    查询指定指数和时间点中，按某排序因子排序的前n个成分股
    
    参数：
        df: 已加载的 merged_components DataFrame
        index_name: 指数名称，例如 '中证500'
        time_point: 时间点，例如 '2023中报'
        top_n: 要返回前多少只股票（按因子从大到小排序）
        sort_factor: 排序因子，例如 '综合质量得分'
    
    返回：
        包含指定列和排序前n个股票的 DataFrame
    """
        # === 1. 定义有序时间点列表 ===
    years = list(range(2015, 2026))
    seasons = ['年报', '中报']
    time_points_all = []

    for y in years:
        time_points_all.append(f'{y}中报')
        time_points_all.append(f'{y}年报')   

    # === 2. 找到当前 time_point 的下一时点，用作调仓权重 ===
    try:
        i = time_points_all.index(time_point)
        next_tp = time_points_all[i + 1]
    except (ValueError, IndexError):
        raise ValueError(f"时间点 {time_point} 无法找到对应的下一报告期")

    # 拼接列名
    col_flag = f'指数成分_{next_tp}_{index_name}'
    col_weight = f'指数权重_{next_tp}_{index_name}'
    col_factor = f'{sort_factor}_{time_point}'

    # 筛选：成分为是 + 权重非空 + 因子非空
    df_filtered = df[
        (df[col_flag] == '是') &
        (df[col_weight].notna()) &
        (df[col_factor].notna())
    ].copy()

    if df_filtered.empty:
        print("筛选后为空，请检查参数是否有误。")
        return pd.DataFrame(columns=['证券代码', '证券名称', col_flag, col_weight, col_factor])

    # 按因子值从大到小排序，取前 top_n 行
    df_top = df_filtered.sort_values(by=col_factor, ascending=False).head(top_n).copy()

    # 返回所需字段
    return df_top[['证券代码', '证券名称', col_flag, col_weight, col_factor]]


# 合并收益数据
def merge_return_data():
    project_root = Path(__file__).parent.parent

    # === 1. 读取原始数据 ===
    df1 = pd.read_excel(project_root / 'data' / 'raw' / '2015-2021月收益.xlsx')
    df2 = pd.read_excel(project_root / 'data' / 'raw' / '2021-2025月收益.xlsx', sheet_name='Sheet2')

    # === 2. 处理 df1（证券在行，日期在列） ===
    # 第一列是证券代码，第二列是证券名称
    df1 = df1.drop(columns=[df1.columns[1]])  # 去掉证券名称
    df1 = df1.rename(columns={df1.columns[0]: '证券代码'})  # 标准化代码列名

    # 将宽格式转为长格式
    df1_long = df1.melt(id_vars='证券代码', var_name='date', value_name='月收益率')
    df1_long['date'] = pd.to_datetime(df1_long['date'])

    # === 3. 处理 df2（日期在行，证券在列） ===
    df2 = df2.rename(columns={df2.columns[0]: 'date'})  # 标准化日期列
    df2['date'] = pd.to_datetime(df2['date'])

    # 转为长格式
    df2_long = df2.melt(id_vars='date', var_name='证券代码', value_name='月收益率')

    # === 4. 合并两个长格式表 ===
    df_all = pd.concat([df1_long, df2_long], ignore_index=True)

    # 可选：按日期、证券代码排序
    df_all = df_all.sort_values(['date', '证券代码']).reset_index(drop=True)

    return df_all

def calculate_group_return():
    project_root = Path(__file__).parent.parent

    # === 1. 读取原始数据 ===
    df_ret = pd.read_csv(project_root / 'data' / 'processed' / 'merged_return_data.csv')
    df_comp = pd.read_csv(project_root / 'data' / 'processed' / 'merged_components.csv')

    #先定义报告节点2015-2025，中报 年报的列表
    #再定义每一个报告节点对应的投资区间（字典），比如2015中报，对应的投资区间是2015.12.31-2016.06.30,2015年报对应2016.06.30-2016.12-31
    #对于每一个{报告节点}，做query_index_portfolio(df=df_ret,index_name='中证全指',time_point={报告节点},group_numbers=[1,2,3,4,5,6,7,8,9,10],sort_factor='综合质量得分')，返回df_group(1-10组)
    #然后遍历df_group的证券代码，去df_ret取这些证券在对应投资区间的月收益率df_ret['证券代码'==][date在投资区间内]的'月收益率'这里单位是%记得处理，计算每个组内的月收益率的平均值，作为该组别的月收益率
    #得到一个新的df_group_return，包含组别，日期（每月），组别月收益率
    #query_index_portfolio()里的参数index_name要作为本函数的参数传入，另外还有一个参数是等权/市值加权。如果是市值加权，在算组的月收益率要按df_group里：指数权重_{报告节点}_{index_name}这一列的权重，计算加权平均值
    return df_group_return


def calculate_group_return(index_name: str, weight_method: str = 'equal') -> pd.DataFrame:
    """
    计算因子排序组合在各报告节点的分组收益率（支持等权和指数权重加权）

    参数：
        index_name: 指数名称，如 "中证全指"
        weight_method: 'equal' 或 'weight'，对应等权 / 指数权重加权

    返回：
        df_group_return: 包含所有报告节点、分组、每月收益的DataFrame
    """
    project_root = Path(__file__).parent.parent

    # === 1. 读取数据 ===
    df_ret = pd.read_csv(project_root / 'data' / 'processed' / 'merged_return_data.csv', parse_dates=['date'])
    df_comp = pd.read_csv(project_root / 'data' / 'processed' / 'merged_components.csv')
    # 把 df_ret 的 date 列转换为 datetime 类型，确保后续可比
    df_ret['date'] = pd.to_datetime(df_ret['date'])
    # === 2. 定义报告节点与投资区间 ===
    report_points = []
    years = list(range(2015, 2026))
    for y in years:
        report_points.append(f"{y}中报")
        report_points.append(f"{y}年报")
    report_points.remove('2025中报')
    report_points.remove('2025年报')
    
    # 定义投资区间（报告期末的半年后）
    period_map = {
        f"{y}中报": (f"{y}-12-31", f"{y+1}-06-30") for y in range(2015, 2025)
    }
    period_map.update({
        f"{y}年报": (f"{y+1}-06-30", f"{y+1}-12-31") for y in range(2015, 2025)
    })

    # === 3. 初始化结果列表 ===
    all_result = []

    for rpt in report_points:
        if rpt not in period_map:
            continue
        start_date, end_date = period_map[rpt]
        start_date = pd.to_datetime(start_date)
        end_date = pd.to_datetime(end_date)

        # === 4. 获取 1-10组组合成分
        df_group = query_index_portfolio(
            df=df_comp,
            index_name=index_name,
            time_point=rpt,
            group_numbers=list(range(1, 11)),
            sort_factor="综合质量得分"
        )
        # 提取rpt的下一个时间点
        try:
            if rpt == '2024年报':
                next_rpt = '2025中报'
            else:
                next_rpt = report_points[report_points.index(rpt) + 1]
        except (ValueError, IndexError):
            next_rpt = None
        for group in df_group[f"{index_name}_{next_rpt}_综合质量得分_组别"].unique():
            df_sub = df_group[df_group[f"{index_name}_{next_rpt}_综合质量得分_组别"] == group]
            codes = df_sub['证券代码'].unique()

            # 提取对应证券在投资区间的月收益
            df_ret_sub = df_ret[(df_ret['证券代码'].isin(codes)) &
                                (df_ret['date'].dt.to_period('M') > start_date.to_period('M')) &
                                (df_ret['date'].dt.to_period('M') <= end_date.to_period('M'))].copy()

            if weight_method == 'equal':
                # 等权：按每月分组求平均
                df_ret_group = df_ret_sub.groupby('date')['月收益率'].mean().reset_index()
            else:
                # 加权：从 df_group 中拿指数权重
                weight_col = f"指数权重_{next_rpt}_{index_name}"
                df_merge = df_ret_sub.merge(df_sub[['证券代码', weight_col]], on='证券代码', how='left')
                df_merge['权重'] = df_merge[weight_col] / df_merge.groupby('date')[weight_col].transform('sum')
                df_ret_group = df_merge.groupby('date').apply(
                    lambda g: (g['月收益率'] * g['权重']).sum()
                ).reset_index(name='月收益率')

            df_ret_group['组别'] = group
            df_ret_group['报告期'] = rpt
            df_ret_group['指数'] = index_name
            df_ret_group['加权方式'] = '等权' if weight_method == 'equal' else '指数权重'
            all_result.append(df_ret_group)

    # === 5. 汇总结果 ===
    df_group_return = pd.concat(all_result, ignore_index=True)
    df_group_return = df_group_return[['指数', '报告期', '加权方式', '组别', 'date', '月收益率']]

    return df_group_return


def group_return_analysis():
    project_root = Path(__file__).parent.parent

    # === 1. 读取原始数据 ===
    df_group_return = pd.read_csv(project_root / 'data' / 'processed' / 'group_return_analysis.csv')
    # df_group_return的数据结构如图（注意收益是%，要处理），然后分组，按日期排好（月频）计算1-10组以及L-S（1组-10组）的总收益率、年化收益率、波动率、sharpe比率、最大回撤，做成的df保存为csv。
    # 之后画两个图：分组收益曲线（只画1，10两组），多空累计净值（第一组-第十组的净值，左轴是每个月收益率，右轴是累计净值）

import numpy as np
import matplotlib.pyplot as plt

def calc_max_drawdown(series):
    cum = (1 + series).cumprod()
    peak = cum.cummax()
    drawdown = (cum - peak) / peak
    return drawdown.min()

def group_return_analysis():
    project_root = Path(__file__).parent.parent

    # === 1. 读取数据 ===
    df = pd.read_csv(project_root / 'outputs' / 'group_return_中证1000_equal.csv', parse_dates=['date'])
    df['月收益率'] = df['月收益率'] / 100  # 百分比转为小数

    result_list = []
    group_ids = sorted(df['组别'].dropna().unique())
    group_ids = [int(g) for g in group_ids if pd.notnull(g)]

    # === 2. 计算各组的净值序列 & 指标 ===
    for group in group_ids:
        df_g = df[df['组别'] == group].sort_values('date')
        monthly_return = df_g['月收益率'].values
        dates = df_g['date'].values

        total_return = np.prod(1 + monthly_return) - 1
        annual_return = (1 + total_return) ** (12 / len(monthly_return)) - 1
        annual_vol = np.std(monthly_return) * np.sqrt(12)
        sharpe = annual_return / annual_vol if annual_vol != 0 else np.nan
        max_dd = calc_max_drawdown(pd.Series(monthly_return))

        result_list.append({
            '组合': group,
            '总收益率': f"{total_return * 100:.2f}%",
            '年化收益率': f"{annual_return * 100:.2f}%",
            '波动率': f"{annual_vol * 100:.2f}%",
            'Sharpe比率': f"{sharpe:.2f}",
            '最大回撤': f"{max_dd * 100:.2f}%"
        })

    # === 3. L–S多空组合 ===
    df_pivot = df.pivot(index='date', columns='组别', values='月收益率')
    df_pivot = df_pivot.sort_index()

    df_pivot['L–S'] = df_pivot[1] - df_pivot[10]
    ls_return = df_pivot['L–S'].dropna()
    total_return = np.prod(1 + ls_return) - 1
    annual_return = (1 + total_return) ** (12 / len(ls_return)) - 1
    annual_vol = np.std(ls_return) * np.sqrt(12)
    sharpe = annual_return / annual_vol if annual_vol != 0 else np.nan
    max_dd = calc_max_drawdown(ls_return)

    result_list.append({
        '组合': 'L–S',
        '总收益率': f"{total_return * 100:.2f}%",
        '年化收益率': f"{annual_return * 100:.2f}%",
        '波动率': f"{annual_vol * 100:.2f}%",
        'Sharpe比率': f"{sharpe:.2f}",
        '最大回撤': f"{max_dd * 100:.2f}%"
    })

    df_result = pd.DataFrame(result_list)

    # === 4. 保存结果 ===
    output_path = project_root / 'outputs' / 'group_return_summary.csv'
    df_result.to_csv(output_path, index=False)
    print(f"结果已保存至 {output_path}")

    # === 5. 绘图：分组收益曲线（组1 vs 10） ===
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False

    plt.figure(figsize=(10, 6))
    for g in [1, 10]:
        nav = (1 + df_pivot[g].dropna()).cumprod()
        plt.plot(nav, label=f'Group {g}')
    plt.title('Group 1 vs Group 10 Cumulative Returns')
    plt.ylabel('净值')
    plt.xlabel('Date')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(project_root / 'outputs' / 'group_nav_1_vs_10.png')
    plt.close()

    # === 6. 绘图：多空收益率 + 累计净值 ===
    fig, ax1 = plt.subplots(figsize=(10, 6))

    # 左轴：每月多空收益
    ax1.bar(df_pivot.index, df_pivot['L–S'], color='lightblue', label='L–S 月收益率')
    ax1.set_ylabel('L–S 月收益率')
    ax1.tick_params(axis='y')

    # 右轴：L–S净值
    ax2 = ax1.twinx()
    ls_nav = (1 + df_pivot['L–S']).cumprod()
    ax2.plot(df_pivot.index, ls_nav, color='darkblue', label='L–S 累计净值')
    ax2.set_ylabel('L–S 累计净值')

    fig.suptitle('L–S 多空组合：收益率 + 累计净值')
    fig.tight_layout()
    fig.savefig(project_root / 'outputs' / 'ls_strategy_curve.png')
    plt.close()
