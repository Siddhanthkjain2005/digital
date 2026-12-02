# Two-part model results (core, groups, engel, diagnostics, sensitivity)
Model sample: 260,510 of 261,746 households with valid adjusted MPCE (1,236 dropped for missing covariates); buyers: 91,961
Logit converged: True (6 it.); Gamma converged: True (15 it.)
Joint test of State/UT effects - logit chi2(35) = 1099.5, p = 3.4e-208; gamma chi2(35) = 729.4, p = 9.3e-131
| effect | est | se | lo | hi |
|---|---|---|---|---|
| MPCE elasticity of E(A) - overall | 1.737 | 0.038 | 1.662 | 1.812 |
| MPCE elasticity of E(A) - participation | 0.752 | 0.021 | 0.712 | 0.792 |
| MPCE elasticity of E(A) - intensity | 0.985 | 0.028 | 0.930 | 1.039 |
| Mean predicted P(A>0) x 100 | 34.568 | 0.321 | 33.939 | 35.197 |
| Mean predicted E(A) (Rs/yr) | 1,544.317 | 31.008 | 1,483.543 | 1,605.092 |
| AME on P(A>0) x 100: Urban vs rural | -0.848 | 0.669 | -2.159 | 0.462 |
| AME on E(A) (Rs/yr): Urban vs rural | -154.174 | 49.899 | -251.974 | -56.373 |
| AME on P(A>0) x 100: Female vs male head | 1.668 | 0.544 | 0.601 | 2.734 |
| AME on E(A) (Rs/yr): Female vs male head | 85.158 | 54.176 | -21.025 | 191.340 |
| AME on P(A>0) x 100: graduate vs not-literate head | 1.237 | 0.925 | -0.576 | 3.049 |
| AME on E(A) (Rs/yr): graduate vs not-literate head | 403.034 | 59.001 | 287.394 | 518.674 |
  [A_computer] sparse indicators merged into reference: ['State: Andaman & Nicobar Islands', 'State: Dadra & Nagar Haveli and Daman & Diu', 'State: Goa', 'State: Ladakh', 'State: Lakshadweep', 'State: Meghalaya', 'State: Puducherry', 'State: Sikkim']
| model | n | buyers | elast_overall | elast_overall_lo | elast_overall_hi | elast_participation | elast_intensity |
|---|---|---|---|---|---|---|---|
| Rural households (basket) | 154,688 | 49,666 | 1.821 | 1.700 | 1.943 | 0.867 | 0.955 |
| Urban households (basket) | 105,822 | 42,295 | 1.596 | 1.515 | 1.677 | 0.560 | 1.035 |
| mobile (all households) | 260,510 | 29,255 | 1.581 | 1.517 | 1.646 | 1.009 | 0.572 |
| computer (all households) | 260,510 | 1,106 | 2.324 | 2.047 | 2.601 | 2.029 | 0.295 |
| audio (all households) | 260,510 | 74,015 | 1.482 | 1.427 | 1.537 | 0.718 | 0.764 |
| diagnostic | value |
|---|---|
| in_sample_auc | 0.6865 |
| link_test_logit_eta2_coef | -0.1905 |
| link_test_logit_eta2_z | -14.9452 |
| link_test_gamma_eta2_coef | 0.0628 |
| link_test_gamma_eta2_z | 3.1437 |
| park_test_lambda | 1.8695 |
| park_test_lambda_se | 0.0159 |
| VIF ln adjusted MPCE | 2.1512 |
| VIF ln household size | 1.7314 |
| VIF Urban | 1.4145 |
| VIF Female head | 1.2077 |
| link_test_logit_eta2_z_quadratic_spec | -12.2126 |
| cv_auc | 0.6836 |
| cv_brier | 0.2052 |
| cv_rmse_positive_gamma | 8,544.3923 |
| cv_rmse_positive_lognormal | 8,803.9049 |
| cv_mae_positive_gamma | 5,141.7593 |
| cv_mae_positive_lognormal | 5,253.6297 |
| cv_rmse_EA_two_part | 5,514.5852 |
| cv_rmse_EA_cell_means | 5,627.8435 |
| cv_mae_EA_two_part | 2,310.9200 |
| cv_mae_EA_cell_means | 2,407.1837 |
| logit_converged | 1 |
| gamma_converged | 1 |
| max_abs_logit_coef | 1.3060 |
| scenario | n | buyers | elasticity | elasticity_lo | elasticity_hi | participation_elasticity | intensity_elasticity | or_urban | ratio_urban_buyers |
|---|---|---|---|---|---|---|---|---|---|
| Main: acquisition A, Gamma, adjusted MPCE | 260,510 | 91,961 | 1.737 | 1.662 | 1.812 | 0.752 | 0.985 | 0.959 | 0.924 |
| Outcome includes repairs (D = A + R) | 260,510 | 144,411 | 1.632 | 1.563 | 1.702 | 0.463 | 1.170 | 0.861 | 0.957 |
| A winsorised at buyers' 99th percentile (Rs 36,735) | 260,510 | 91,961 | 1.662 | 1.597 | 1.728 | 0.752 | 0.910 | 0.959 | 0.933 |
| Excluding households that received a free device | 259,910 | 91,666 | 1.737 | 1.662 | 1.813 | 0.753 | 0.984 | 0.960 | 0.928 |
| Log-normal positive part (WLS on ln A) | 260,510 | 91,961 | 1.866 | 1.798 | 1.935 | 0.752 | 1.114 | 0.959 | 0.919 |
| Unadjusted MPCE | 260,510 | 91,961 | 2.130 | 2.061 | 2.199 | 0.821 | 1.310 | 0.937 | 0.866 |
| Extended covariates (internet use, members 15-29) | 260,510 | 91,961 | 1.608 | 1.538 | 1.679 | 0.650 | 0.959 | 0.903 | 0.914 |
| Quadratic in ln MPCE (average elasticity) | 260,510 | 91,961 | 1.745 | 1.682 | 1.807 | 0.802 | 0.943 | 0.959 | 0.929 |
