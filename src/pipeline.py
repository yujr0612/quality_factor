from pathlib import Path
from quality_factor_calculate import process_profitability_factor, save_df_to_excel

def process_and_save_profitability_factor():
    """
    处理并保存盈利能力因子

    参数:
        data_path (str or Path): 数据文件路径，默认为 None，表示使用默认路径
    """
    # 获取项目根目录
    project_root = Path(__file__).parent.parent
    save_path = project_root / 'data' / 'processed' / 'profitability_factor_result.csv'
    
    zscore_df = process_profitability_factor()
    save_df_to_excel(zscore_df, save_path)
    return zscore_df

def process_and_save_profit_realibility_factor():
    """
    处理并保存盈利质量因子

    参数:
        data_path (str or Path): 数据文件路径，默认为 None，表示使用默认路径
    """
    from quality_factor_calculate import process_profit_realibility_factor  # 延迟导入避免循环导入
    project_root = Path(__file__).parent.parent
    save_path = project_root / 'data' / 'processed' / 'profit_realibility_factor_result.csv'

    result_df = process_profit_realibility_factor()
    save_df_to_excel(result_df, save_path)
    return result_df

def process_and_save_profit_stability_factor():
    """
    处理并保存盈利稳定性因子

    参数:
        data_path (str or Path): 数据文件路径，默认为 None，表示使用默认路径
    """
    from quality_factor_calculate import process_profit_stability_factor
    project_root = Path(__file__).parent.parent
    save_path = project_root / 'data' / 'processed' / 'profit_stability_factor_result.csv'

    result_df = process_profit_stability_factor()
    save_df_to_excel(result_df, save_path)
    return result_df

def process_and_save_capital_structure_factor():
    """
    处理并保存资本结构因子
    """
    from quality_factor_calculate import process_capital_structure_factor
    project_root = Path(__file__).parent.parent
    save_path = project_root / 'data' / 'processed' / 'capital_structure_factor_result.csv'
    result_df = process_capital_structure_factor()
    save_df_to_excel(result_df, save_path)
    return result_df

def process_and_save_all_quality_factor():
    """
    处理并保存所有质量因子
    """
    from quality_factor_calculate import process_all_quality_factor
    project_root = Path(__file__).parent.parent
    save_path = project_root / 'data' / 'processed' / 'all_quality_factor_result.csv'
    result_df = process_all_quality_factor()
    save_df_to_excel(result_df, save_path)
    return result_df

from quality_factor_calculate import factor_correlation_analysis, process_all_quality_factor

def process_and_save_merged_index_components():
    """
    执行 merge_index_components，并保存结果到 processed 目录
    """
    from return_calculate import merge_components
    project_root = Path(__file__).parent.parent
    save_path = project_root / 'data' / 'processed' / 'merged_components.csv'
    df = merge_components()
    df.to_csv(save_path, index=False)
    return df

def process_and_save_merged_return_data():
    """
    执行 merge_return_data，并将结果保存到 outputs 目录下的 merged_return_data.csv
    """
    from return_calculate import merge_return_data
    project_root = Path(__file__).parent.parent
    save_path = project_root / 'outputs' / 'merged_return_data.csv'
    df = merge_return_data()
    save_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(save_path, index=False)
    return df

def process_and_save_group_return(index_name: str, weight_method: str = 'equal'):
    """
    调用 calculate_group_return，结果保存到 outputs 目录下的 group_return_{index_name}_{weight_method}.csv 并返回 DataFrame
    """
    from return_calculate import calculate_group_return
    project_root = Path(__file__).parent.parent
    df = calculate_group_return(index_name=index_name, weight_method=weight_method)
    save_path = project_root / 'outputs' / f'group_return_{index_name}_{weight_method}.csv'
    save_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(save_path, index=False)
    return df


if __name__ == '__main__':
    #zscore_df = process_and_save_profitability_factor()
    #print("盈利能力因子处理完成并保存，结果如下：")
    #print(zscore_df.head(5))
    #result_df = process_and_save_profit_realibility_factor()
    #print("盈利质量因子处理完成并保存，结果如下：")
    #print(result_df.head(5))
    #stability_df = process_and_save_profit_stability_factor()
    #print("盈利稳定性因子处理完成并保存，结果如下：")
    #print(stability_df.head(5))
    #capital_structure_df = process_and_save_capital_structure_factor()
    #print("资本结构因子处理完成并保存，结果如下：")
    #print(capital_structure_df.head(5))
    #all_quality_df = process_and_save_all_quality_factor()
    #print("所有质量因子处理完成并保存，结果如下：")
    #composite_score_cols = [col for col in all_quality_df.columns if '综合质量得分' in col]
    #for col in composite_score_cols:
    #    print(f"{col}: 非空值数量 = {all_quality_df[col].count()}")
    #print(all_quality_df.head(5))
    #factor_correlation_analysis()
    #print("质量因子相关性分析完成")
    #merged_components_df = process_and_save_merged_index_components()
    #print("合并指数成分完成并保存，结果如下：")
    #print(merged_components_df.head(5))
    #merged_return_data_df = process_and_save_merged_return_data()
    #print("合并收益数据完成并保存，结果如下：")
    #print(merged_return_data_df.head(5))
    #group_return_df = process_and_save_group_return(index_name='中证1000', weight_method='weighted')
    #print("组别收益率计算完成并保存，结果如下：")
    #print(group_return_df.head(5))
    from strategy_perform import draw_line_chart

    codes = ['000300', '000906', '000905', '000852']
    for code in codes:
        draw_line_chart(code)
  