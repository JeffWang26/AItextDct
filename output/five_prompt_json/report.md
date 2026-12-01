# Five prompted detector conditions

Complete cases use the same authors across all five prompts and all three candidate types. Human vs k0 and human vs k4 are evaluated separately. Intervals are nominal paired 95% author-bootstrap intervals. Error rates use the uncalibrated rule score > 50.

| Dataset | AI comparison | Prompt | Authors | AUROC [95% CI] | Human FPR | AI recall |
|---|---|---:|---:|---:|---:|---:|
| abstract_generation_user | k0 | 1 | 99 | 0.847 [0.795, 0.894] | 35.4% | 92.9% |
| abstract_generation_user | k0 | 2 | 99 | 0.659 [0.588, 0.736] | 39.4% | 79.8% |
| abstract_generation_user | k0 | 3 | 99 | 0.760 [0.693, 0.819] | 30.3% | 79.8% |
| abstract_generation_user | k0 | 4 | 99 | 0.904 [0.866, 0.939] | 21.2% | 90.9% |
| abstract_generation_user | k0 | 5 | 99 | 0.844 [0.790, 0.897] | 14.1% | 69.7% |
| abstract_generation_user | k4 | 1 | 99 | 0.762 [0.707, 0.820] | 35.4% | 80.8% |
| abstract_generation_user | k4 | 2 | 99 | 0.654 [0.585, 0.728] | 39.4% | 73.7% |
| abstract_generation_user | k4 | 3 | 99 | 0.689 [0.629, 0.747] | 30.3% | 61.6% |
| abstract_generation_user | k4 | 4 | 99 | 0.834 [0.780, 0.883] | 21.2% | 74.7% |
| abstract_generation_user | k4 | 5 | 99 | 0.754 [0.692, 0.811] | 14.1% | 49.5% |
| product_review_user | k0 | 1 | 87 | 0.847 [0.792, 0.899] | 4.6% | 23.0% |
| product_review_user | k0 | 2 | 87 | 0.858 [0.806, 0.902] | 4.6% | 29.9% |
| product_review_user | k0 | 3 | 87 | 0.781 [0.720, 0.840] | 12.6% | 32.2% |
| product_review_user | k0 | 4 | 87 | 0.881 [0.829, 0.924] | 2.3% | 14.9% |
| product_review_user | k0 | 5 | 87 | 0.894 [0.846, 0.936] | 0.0% | 23.0% |
| product_review_user | k4 | 1 | 87 | 0.830 [0.778, 0.881] | 4.6% | 27.6% |
| product_review_user | k4 | 2 | 87 | 0.798 [0.741, 0.848] | 4.6% | 20.7% |
| product_review_user | k4 | 3 | 87 | 0.726 [0.663, 0.786] | 12.6% | 33.3% |
| product_review_user | k4 | 4 | 87 | 0.848 [0.791, 0.896] | 2.3% | 12.6% |
| product_review_user | k4 | 5 | 87 | 0.825 [0.771, 0.878] | 0.0% | 18.4% |
| topic_writing_user | k0 | 1 | 91 | 0.805 [0.755, 0.855] | 0.0% | 18.7% |
| topic_writing_user | k0 | 2 | 91 | 0.869 [0.818, 0.916] | 1.1% | 8.8% |
| topic_writing_user | k0 | 3 | 91 | 0.754 [0.684, 0.818] | 0.0% | 17.6% |
| topic_writing_user | k0 | 4 | 91 | 0.801 [0.746, 0.853] | 0.0% | 9.9% |
| topic_writing_user | k0 | 5 | 91 | 0.808 [0.754, 0.862] | 1.1% | 14.3% |
| topic_writing_user | k4 | 1 | 91 | 0.723 [0.658, 0.784] | 0.0% | 11.0% |
| topic_writing_user | k4 | 2 | 91 | 0.773 [0.703, 0.836] | 1.1% | 8.8% |
| topic_writing_user | k4 | 3 | 91 | 0.724 [0.656, 0.787] | 0.0% | 16.5% |
| topic_writing_user | k4 | 4 | 91 | 0.706 [0.638, 0.767] | 0.0% | 7.7% |
| topic_writing_user | k4 | 5 | 91 | 0.673 [0.610, 0.737] | 1.1% | 7.7% |

## Paired AUROC differences

| Dataset | AI comparison | Prompt A − B | AUROC difference [95% CI] |
|---|---|---|---:|
| abstract_generation_user | k0 | 2 − 1 | -0.188 [-0.263, -0.111] |
| abstract_generation_user | k0 | 3 − 1 | -0.087 [-0.152, -0.029] |
| abstract_generation_user | k0 | 2 − 3 | -0.101 [-0.185, -0.013] |
| abstract_generation_user | k0 | 4 − 1 | +0.057 [+0.008, +0.112] |
| abstract_generation_user | k0 | 5 − 4 | -0.060 [-0.115, -0.007] |
| abstract_generation_user | k4 | 2 − 1 | -0.107 [-0.187, -0.029] |
| abstract_generation_user | k4 | 3 − 1 | -0.073 [-0.140, -0.013] |
| abstract_generation_user | k4 | 2 − 3 | -0.034 [-0.116, +0.052] |
| abstract_generation_user | k4 | 4 − 1 | +0.073 [+0.020, +0.124] |
| abstract_generation_user | k4 | 5 − 4 | -0.080 [-0.142, -0.019] |
| product_review_user | k0 | 2 − 1 | +0.011 [-0.056, +0.071] |
| product_review_user | k0 | 3 − 1 | -0.066 [-0.130, -0.002] |
| product_review_user | k0 | 2 − 3 | +0.076 [+0.001, +0.146] |
| product_review_user | k0 | 4 − 1 | +0.034 [-0.014, +0.079] |
| product_review_user | k0 | 5 − 4 | +0.013 [-0.039, +0.065] |
| product_review_user | k4 | 2 − 1 | -0.032 [-0.094, +0.031] |
| product_review_user | k4 | 3 − 1 | -0.104 [-0.165, -0.041] |
| product_review_user | k4 | 2 − 3 | +0.072 [-0.009, +0.150] |
| product_review_user | k4 | 4 − 1 | +0.018 [-0.025, +0.065] |
| product_review_user | k4 | 5 − 4 | -0.023 [-0.086, +0.043] |
| topic_writing_user | k0 | 2 − 1 | +0.064 [+0.010, +0.115] |
| topic_writing_user | k0 | 3 − 1 | -0.051 [-0.109, +0.001] |
| topic_writing_user | k0 | 2 − 3 | +0.115 [+0.056, +0.183] |
| topic_writing_user | k0 | 4 − 1 | -0.004 [-0.051, +0.040] |
| topic_writing_user | k0 | 5 − 4 | +0.006 [-0.048, +0.063] |
| topic_writing_user | k4 | 2 − 1 | +0.050 [-0.016, +0.113] |
| topic_writing_user | k4 | 3 − 1 | +0.001 [-0.055, +0.059] |
| topic_writing_user | k4 | 2 − 3 | +0.049 [-0.019, +0.115] |
| topic_writing_user | k4 | 4 − 1 | -0.017 [-0.073, +0.038] |
| topic_writing_user | k4 | 5 − 4 | -0.033 [-0.089, +0.025] |

## Response audit

- abstract_generation_user: 1499/1500 valid. Errors: {'invalid_json_or_fields': 1}.
- product_review_user: 1465/1500 valid. Errors: {'content_filter': 32, 'length': 3}.
- topic_writing_user: 1471/1500 valid. Errors: {'content_filter': 28, 'length': 1}.
- Estimated total API cost at repository rates: $1.5759.
