## Chain contrasts

| policy | contrast | metric | K = 10 | K = 25 | K = 50 |
|---|---|---|---|---|---|
| base_stock | extra_stage | retailer_stockout_days | 0.5 (p=0.53, r=0.14) | 0.5 (p=0.53, r=0.14) | 0.5 (p=0.53, r=0.14) |
| base_stock | extra_stage | total_cost | 7,269.8 (p=1.9e-09, r=1.00) | 12,729.8 (p=1.9e-09, r=1.00) | 21,829.8 (p=1.9e-09, r=1.00) |
| base_stock | sea_leg | retailer_stockout_days | 1.0 (p=0.21, r=0.27) | 1.0 (p=0.21, r=0.27) | 1.0 (p=0.21, r=0.27) |
| base_stock | sea_leg | total_cost | 1,669.7 (p=1.9e-09, r=1.00) | 1,669.7 (p=1.9e-09, r=1.00) | 1,669.7 (p=1.9e-09, r=1.00) |
| base_stock | total | retailer_stockout_days | 1.5 (p=0.091, r=0.36) | 1.5 (p=0.091, r=0.36) | 1.5 (p=0.091, r=0.36) |
| base_stock | total | total_cost | 8,994.4 (p=1.9e-09, r=1.00) | 14,454.4 (p=1.9e-09, r=1.00) | 23,554.4 (p=1.9e-09, r=1.00) |
| ma_order_up_to | extra_stage | retailer_stockout_days | -14.5 (p=1.7e-06, r=-1.00) | -14.5 (p=1.7e-06, r=-1.00) | -14.5 (p=1.7e-06, r=-1.00) |
| ma_order_up_to | extra_stage | total_cost | 10,045.7 (p=1.9e-09, r=1.00) | 15,210.9 (p=1.9e-09, r=1.00) | 23,823.4 (p=1.9e-09, r=1.00) |
| ma_order_up_to | sea_leg | retailer_stockout_days | 4.0 (p=2.4e-06, r=1.00) | 4.0 (p=2.4e-06, r=1.00) | 4.0 (p=2.4e-06, r=1.00) |
| ma_order_up_to | sea_leg | total_cost | 338.4 (p=3.1e-07, r=0.93) | 338.4 (p=3.1e-07, r=0.93) | 338.4 (p=3.1e-07, r=0.93) |
| ma_order_up_to | total | retailer_stockout_days | -11.0 (p=1.7e-06, r=-1.00) | -11.0 (p=1.7e-06, r=-1.00) | -11.0 (p=1.7e-06, r=-1.00) |
| ma_order_up_to | total | total_cost | 10,284.9 (p=1.9e-09, r=1.00) | 15,442.0 (p=1.9e-09, r=1.00) | 24,174.4 (p=1.9e-09, r=1.00) |
| random | extra_stage | retailer_stockout_days | -5.5 (p=0.55, r=-0.13) | -5.5 (p=0.55, r=-0.13) | -5.5 (p=0.55, r=-0.13) |
| random | extra_stage | total_cost | 87,491.7 (p=0.088, r=0.36) | 92,779.2 (p=0.073, r=0.38) | 101,591.7 (p=0.045, r=0.42) |
| random | sea_leg | retailer_stockout_days | 0.0 (p=0.0041, r=1.00) | 0.0 (p=0.0041, r=1.00) | 0.0 (p=0.0041, r=1.00) |
| random | sea_leg | total_cost | 284.2 (p=0.05, r=0.41) | 284.2 (p=0.05, r=0.41) | 284.2 (p=0.05, r=0.41) |
| random | total | retailer_stockout_days | -5.0 (p=0.61, r=-0.11) | -5.0 (p=0.61, r=-0.11) | -5.0 (p=0.61, r=-0.11) |
| random | total | total_cost | 87,515.3 (p=0.084, r=0.36) | 92,802.8 (p=0.073, r=0.38) | 101,615.3 (p=0.045, r=0.42) |
| s_S | extra_stage | retailer_stockout_days | -6.0 (p=0.00029, r=-0.77) | -2.5 (p=0.0063, r=-0.60) | -3.0 (p=0.18, r=-0.28) |
| s_S | extra_stage | total_cost | 6,747.2 (p=1.9e-09, r=1.00) | 9,035.4 (p=1.9e-09, r=1.00) | 13,551.0 (p=1.9e-09, r=1.00) |
| s_S | sea_leg | retailer_stockout_days | 3.0 (p=0.00018, r=0.82) | 5.0 (p=0.00029, r=0.76) | -3.5 (p=0.51, r=-0.14) |
| s_S | sea_leg | total_cost | 1,943.5 (p=1.7e-06, r=1.00) | 1,995.1 (p=3.7e-09, r=1.00) | 853.2 (p=0.00019, r=0.74) |
| s_S | total | retailer_stockout_days | -2.0 (p=0.26, r=-0.24) | 1.0 (p=0.16, r=0.30) | -2.5 (p=0.012, r=-0.53) |
| s_S | total | total_cost | 8,434.5 (p=1.9e-09, r=1.00) | 10,994.6 (p=1.9e-09, r=1.00) | 14,252.8 (p=1.9e-09, r=1.00) |
| shared_pos_order_up_to | extra_stage | retailer_stockout_days | 1.0 (p=0.027, r=0.47) | 1.0 (p=0.027, r=0.47) | -10.0 (p=1.7e-06, r=-1.00) |
| shared_pos_order_up_to | extra_stage | total_cost | 9,766.9 (p=1.9e-09, r=1.00) | 15,226.9 (p=1.9e-09, r=1.00) | 23,561.0 (p=1.9e-09, r=1.00) |
| shared_pos_order_up_to | sea_leg | retailer_stockout_days | -7.0 (p=1.7e-06, r=-1.00) | -7.0 (p=1.7e-06, r=-1.00) | 4.0 (p=2.4e-06, r=1.00) |
| shared_pos_order_up_to | sea_leg | total_cost | -120.7 (p=0.78, r=0.06) | -113.2 (p=0.76, r=0.06) | 417.5 (p=3.5e-08, r=0.97) |
| shared_pos_order_up_to | total | retailer_stockout_days | -6.0 (p=5.3e-06, r=-1.00) | -6.0 (p=5.3e-06, r=-1.00) | -6.0 (p=5.3e-06, r=-1.00) |
| shared_pos_order_up_to | total | total_cost | 9,650.8 (p=1.9e-09, r=1.00) | 15,095.8 (p=1.9e-09, r=1.00) | 24,170.8 (p=1.9e-09, r=1.00) |
| sterman | extra_stage | retailer_stockout_days | 0.0 (p=0.046, r=-1.00) | 0.0 (p=0.046, r=-1.00) | 0.0 (p=0.046, r=-1.00) |
| sterman | extra_stage | total_cost | 25,374.4 (p=1.9e-09, r=1.00) | 30,765.6 (p=1.9e-09, r=1.00) | 39,784.7 (p=1.9e-09, r=1.00) |
| sterman | sea_leg | retailer_stockout_days | 0.0 (p=1, r=0.00) | 0.0 (p=1, r=0.00) | 0.0 (p=1, r=0.00) |
| sterman | sea_leg | total_cost | -200.0 (p=3.7e-09, r=-1.00) | -204.7 (p=1.9e-09, r=-1.00) | -224.6 (p=1.9e-09, r=-1.00) |
| sterman | total | retailer_stockout_days | 0.0 (p=0.046, r=-1.00) | 0.0 (p=0.046, r=-1.00) | 0.0 (p=0.046, r=-1.00) |
| sterman | total | total_cost | 25,214.7 (p=1.9e-09, r=1.00) | 30,606.3 (p=1.9e-09, r=1.00) | 39,549.6 (p=1.9e-09, r=1.00) |

## Policy minus tuned base-stock

| chain | policy | metric | K = 10 | K = 25 | K = 50 |
|---|---|---|---|---|---|
| control | ma_order_up_to | retailer_stockout_days | -10.5 (p=2e-06, r=-0.99) | -10.5 (p=2e-06, r=-0.99) | -10.5 (p=2e-06, r=-0.99) |
| control | ma_order_up_to | total_cost | 2,455.1 (p=1.9e-09, r=1.00) | 2,396.6 (p=1.9e-09, r=1.00) | 2,296.6 (p=1.9e-09, r=1.00) |
| control | random | retailer_stockout_days | 165.0 (p=2.1e-05, r=0.89) | 165.0 (p=2.1e-05, r=0.89) | 165.0 (p=2.1e-05, r=0.89) |
| control | random | total_cost | 269,579.7 (p=1.9e-09, r=1.00) | 269,294.7 (p=1.9e-09, r=1.00) | 268,819.7 (p=1.9e-09, r=1.00) |
| control | s_S | retailer_stockout_days | 3.0 (p=0.00032, r=0.79) | 1.5 (p=0.097, r=0.35) | 2.5 (p=0.031, r=0.47) |
| control | s_S | total_cost | -1,004.9 (p=4.7e-08, r=-0.97) | -6,250.0 (p=1.9e-09, r=-1.00) | -16,959.9 (p=1.9e-09, r=-1.00) |
| control | shared_pos_order_up_to | retailer_stockout_days | -13.0 (p=2.5e-06, r=-1.00) | -13.0 (p=2.5e-06, r=-1.00) | -13.0 (p=2.5e-06, r=-1.00) |
| control | shared_pos_order_up_to | total_cost | 1,857.3 (p=1.9e-09, r=1.00) | 1,857.3 (p=1.9e-09, r=1.00) | 1,857.3 (p=1.9e-09, r=1.00) |
| control | sterman | retailer_stockout_days | -34.5 (p=1.7e-06, r=-1.00) | -34.5 (p=1.7e-06, r=-1.00) | -34.5 (p=1.7e-06, r=-1.00) |
| control | sterman | total_cost | 21,720.2 (p=1.9e-09, r=1.00) | 21,690.2 (p=1.9e-09, r=1.00) | 21,640.2 (p=1.9e-09, r=1.00) |
| double_insular | ma_order_up_to | retailer_stockout_days | -25.0 (p=1.7e-06, r=-1.00) | -25.0 (p=1.7e-06, r=-1.00) | -25.0 (p=1.7e-06, r=-1.00) |
| double_insular | ma_order_up_to | total_cost | 3,836.7 (p=1.9e-09, r=1.00) | 3,446.7 (p=1.9e-09, r=1.00) | 2,876.5 (p=1.9e-09, r=1.00) |
| double_insular | random | retailer_stockout_days | 132.5 (p=0.00032, r=0.77) | 132.5 (p=0.00032, r=0.77) | 132.5 (p=0.00032, r=0.77) |
| double_insular | random | total_cost | 303,497.5 (p=1.9e-09, r=1.00) | 303,107.5 (p=1.9e-09, r=1.00) | 302,457.5 (p=1.9e-09, r=1.00) |
| double_insular | s_S | retailer_stockout_days | 0.0 (p=0.79, r=0.06) | 0.5 (p=0.31, r=0.22) | -3.0 (p=0.088, r=-0.38) |
| double_insular | s_S | total_cost | -1,533.0 (p=9.3e-09, r=-0.99) | -9,975.3 (p=1.9e-09, r=-1.00) | -26,336.7 (p=1.9e-09, r=-1.00) |
| double_insular | shared_pos_order_up_to | retailer_stockout_days | -20.0 (p=1.7e-06, r=-1.00) | -20.0 (p=1.7e-06, r=-1.00) | -20.0 (p=1.7e-06, r=-1.00) |
| double_insular | shared_pos_order_up_to | total_cost | 2,523.8 (p=1.9e-09, r=1.00) | 2,523.8 (p=1.9e-09, r=1.00) | 2,523.8 (p=1.9e-09, r=1.00) |
| double_insular | sterman | retailer_stockout_days | -34.0 (p=1.7e-06, r=-1.00) | -34.0 (p=1.7e-06, r=-1.00) | -34.0 (p=1.7e-06, r=-1.00) |
| double_insular | sterman | total_cost | 37,856.0 (p=1.9e-09, r=1.00) | 37,781.0 (p=1.9e-09, r=1.00) | 37,708.6 (p=1.9e-09, r=1.00) |
| land_control | ma_order_up_to | retailer_stockout_days | -28.0 (p=1.7e-06, r=-1.00) | -28.0 (p=1.7e-06, r=-1.00) | -28.0 (p=1.7e-06, r=-1.00) |
| land_control | ma_order_up_to | total_cost | 5,064.8 (p=1.9e-09, r=1.00) | 4,727.3 (p=1.9e-09, r=1.00) | 4,164.8 (p=1.9e-09, r=1.00) |
| land_control | random | retailer_stockout_days | 135.0 (p=0.00029, r=0.77) | 135.0 (p=0.00029, r=0.77) | 135.0 (p=0.00029, r=0.77) |
| land_control | random | total_cost | 304,709.9 (p=1.9e-09, r=1.00) | 304,319.9 (p=1.9e-09, r=1.00) | 303,669.9 (p=1.9e-09, r=1.00) |
| land_control | s_S | retailer_stockout_days | -2.5 (p=0.046, r=-0.42) | -2.5 (p=0.046, r=-0.42) | 0.0 (p=0.89, r=0.03) |
| land_control | s_S | total_cost | -1,877.1 (p=1.9e-09, r=-1.00) | -10,517.1 (p=1.9e-09, r=-1.00) | -25,613.1 (p=1.9e-09, r=-1.00) |
| land_control | shared_pos_order_up_to | retailer_stockout_days | -10.0 (p=3.5e-06, r=-0.99) | -10.0 (p=3.5e-06, r=-0.99) | -23.0 (p=1.7e-06, r=-1.00) |
| land_control | shared_pos_order_up_to | total_cost | 3,990.3 (p=1.9e-09, r=1.00) | 3,982.8 (p=1.9e-09, r=1.00) | 3,610.7 (p=1.9e-09, r=1.00) |
| land_control | sterman | retailer_stockout_days | -34.5 (p=1.7e-06, r=-1.00) | -34.5 (p=1.7e-06, r=-1.00) | -34.5 (p=1.7e-06, r=-1.00) |
| land_control | sterman | total_cost | 39,772.3 (p=1.9e-09, r=1.00) | 39,697.3 (p=1.9e-09, r=1.00) | 39,593.7 (p=1.9e-09, r=1.00) |

## Cost ranking (1 = cheapest)

| chain | policy | K = 10 | K = 25 | K = 50 |
|---|---|---|---|---|
| control | base_stock | 2 | 2 | 2 |
| control | ma_order_up_to | 4 | 4 | 4 |
| control | random | 6 | 6 | 6 |
| control | s_S | 1 | 1 | 1 |
| control | shared_pos_order_up_to | 3 | 3 | 3 |
| control | sterman | 5 | 5 | 5 |
| double_insular | base_stock | 2 | 2 | 2 |
| double_insular | ma_order_up_to | 4 | 4 | 4 |
| double_insular | random | 6 | 6 | 6 |
| double_insular | s_S | 1 | 1 | 1 |
| double_insular | shared_pos_order_up_to | 3 | 3 | 3 |
| double_insular | sterman | 5 | 5 | 5 |
| land_control | base_stock | 2 | 2 | 2 |
| land_control | ma_order_up_to | 4 | 4 | 4 |
| land_control | random | 6 | 6 | 6 |
| land_control | s_S | 1 | 1 | 1 |
| land_control | shared_pos_order_up_to | 3 | 3 | 3 |
| land_control | sterman | 5 | 5 | 5 |

## Fixed order fees as a share of tuned base-stock's cost

| chain | K = 10 | K = 25 | K = 50 |
|---|---|---|---|
| control | 29% | 50% | 67% |
| double_insular | 32% | 54% | 70% |
| land_control | 33% | 55% | 71% |
