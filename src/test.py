from strategy_perform import data_combine
import pandas as pd
from pathlib import Path

if __name__ == '__main__':
    codes = ['000300', '000906', '000905', '000852']

    project_root = Path(__file__).parent.parent
    save_dir = project_root / 'data' / 'processed'
    save_dir.mkdir(parents=True, exist_ok=True)

    from strategy_perform import calculate_metrics

    metrics_list = []
    for code in codes:
        metrics_dict = calculate_metrics(code)
        # metrics_dict: {code: {指标: value, ...}}
        if code in metrics_dict:
            row = metrics_dict[code]
            row['code'] = code  # 保留code名
            metrics_list.append(row)
        else:
            # 不存在或出错时，添加特殊行
            metrics_list.append({'code': code, **{k: None for k in ['累计收益率','年化收益率','基准累计收益率','年化波动率','Sharpe比率','最大回撤','Alpha','Beta','质量指数相关性']}})

    df_metrics = pd.DataFrame(metrics_list)
    save_path = save_dir / 'qual_stra_halfy_metrics.csv'
    df_metrics.to_csv(save_path, index=False)
    print(f"Metrics saved to {save_path}")

