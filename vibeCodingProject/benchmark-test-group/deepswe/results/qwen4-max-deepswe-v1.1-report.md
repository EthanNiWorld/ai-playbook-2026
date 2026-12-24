# qwen4-max — DeepSWE v1.1 实测结果

> 状态：complete；生成时间：2026-12-24T11:58:40.087687+00:00

## 汇总

| 指标 | 结果 |
|---|---:|
| 完成 / 预期题数 | 113 / 113 |
| 通过 / 失败 | 80 / 33 |
| 通过率（真实水平，全题计） | 70.8% |
| 辅助参考：仅有效 0/1 reward 题通过率 | 72.07% |
| 模型侧异常（已按未通过计） / 基础设施异常 | 2 / 0 |
| 完整 113 题分数有效 | True |
| 整批墙钟时间（秒） | 27851.78 |
| 并发调度 | 4 → 8 |
| 输入 / 缓存命中 token | 944098250 / 926443008 |
| 输出 / 其中思考 token | 9190133 / 5608812 |
| 总 token | 953288383 |

主口径通过率为 `passed_tasks / scored_tasks`（113 题全计，模型自身异常导致的不通过按失败计）；仅有效 0/1 reward 题的口径作为辅助参考。基础设施异常不计 0 分，单独列示。

## 模型侧异常（按未通过计）

| Task | Trial | 异常类型 | 归因 |
|---|---|---|---|
| datacurve/koota-composite-trait-aspects | koota-composite-trait-aspects__8g6b4En | VerifierTimeoutError | After the model patch was applied, the verifier's hidden test `vitest run tests/aspect.test.ts` spun at ~100% CPU past the 30-minute verifier timeout; baseline suites finished quickly before it, so the hang is caused by the model patch. |
| datacurve/opa-template-string-reconstruction | opa-template-string-reconstructi__LfjsVTS | NonZeroAgentExitCodeError | Agent executed `pkill -f "opa"`, which matched its own mini-swe-agent command line (containing the task description "OPA ...") and sent SIGTERM to itself (exit 143); the verifier still completed and returned reward=0. |

## 逐题结果

| Task | 状态 | 输入 | 输出 | 思考 | 总 token | Agent 秒 | 验证秒 | 总耗时秒 | 异常 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| datacurve/abs-module-cache-flags | passed | 3843398 | 61354 | 35210 | 3904752 | 902.901 | 39.227 | 1072.451 |  |
| datacurve/abs-stepped-slices | passed | 5069948 | 62385 | 36245 | 5132333 | 920.575 | 34.807 | 1325.004 |  |
| datacurve/actionlint-action-pinning-lint | passed | 6652538 | 69187 | 35519 | 6721725 | 810.494 | 33.755 | 992.999 |  |
| datacurve/adaptix-name-mapping-aliases | passed | 11153549 | 84920 | 55280 | 11238469 | 1234.566 | 42.863 | 1429.563 |  |
| datacurve/aiomonitor-task-snapshots-diff | failed | 3862861 | 59110 | 30685 | 3921971 | 715.724 | 23.738 | 846.565 |  |
| datacurve/anko-default-function-arguments | passed | 6667225 | 109529 | 87683 | 6776754 | 1440.022 | 36.109 | 1581.564 |  |
| datacurve/anko-typed-variable-bindings | failed | 2695366 | 57365 | 32075 | 2752731 | 693.159 | 40.812 | 843.872 |  |
| datacurve/arcane-drift-detection-baselines | passed | 9759117 | 68056 | 28150 | 9827173 | 1071.839 | 206.008 | 1608.728 |  |
| datacurve/arktype-json-schema-refs-dependencies | passed | 11405365 | 108403 | 67545 | 11513768 | 1696.61 | 75.873 | 1933.496 |  |
| datacurve/awilix-async-container-initialization | failed | 3427670 | 67059 | 40843 | 3494729 | 813.961 | 26.105 | 953.984 |  |
| datacurve/bandit-incremental-cache-control | passed | 8455804 | 84844 | 40483 | 8540648 | 1554.639 | 72.577 | 1713.415 |  |
| datacurve/bandit-interprocedural-taint-checks | passed | 3226028 | 65185 | 38261 | 3291213 | 762.122 | 29.961 | 884.659 |  |
| datacurve/bandit-structured-nosec-directives | failed | 7034810 | 85640 | 54894 | 7120450 | 1206.032 | 25.925 | 1344.892 |  |
| datacurve/boa-hierarchical-evaluation-cancellation | passed | 15583080 | 85738 | 41596 | 15668818 | 2147.118 | 192.387 | 2651.234 |  |
| datacurve/cattrs-partial-structuring-recovery | passed | 4573291 | 60728 | 35720 | 4634019 | 847.194 | 18.916 | 955.539 |  |
| datacurve/clack-async-autocomplete-options | failed | 3038336 | 69700 | 41875 | 3108036 | 923.979 | 34.258 | 1088.393 |  |
| datacurve/claude-code-by-agents-recursive-delegation | passed | 2985516 | 67246 | 46170 | 3052762 | 775.618 | 17.063 | 1002.59 |  |
| datacurve/cliffy-config-file-parsing | passed | 6768329 | 80995 | 53453 | 6849324 | 936.447 | 23.503 | 1248.688 |  |
| datacurve/csstree-shorthand-expansion-compression | passed | 2842064 | 87422 | 54448 | 2929486 | 942.651 | 16.215 | 1092.393 |  |
| datacurve/dasel-html-document-format | passed | 1902092 | 51454 | 28271 | 1953546 | 591.819 | 43.36 | 820.579 |  |
| datacurve/dateutil-rfc5545-timezone-interop | failed | 7228166 | 101842 | 56774 | 7330008 | 1152.446 | 21.434 | 1264.386 |  |
| datacurve/drizzle-orm-window-function-builders | passed | 7297275 | 62054 | 29701 | 7359329 | 1126.79 | 24.486 | 1322.183 |  |
| datacurve/dynamodb-toolbox-conditional-attribute-requirements | passed | 16614336 | 85147 | 49863 | 16699483 | 1839.389 | 53.33 | 2009.276 |  |
| datacurve/dynamodb-toolbox-lazy-recursive-schemas | passed | 25881997 | 120501 | 67559 | 26002498 | 2434.416 | 51.315 | 2866.115 |  |
| datacurve/effect-sse-httpapi-streaming | failed | 12305975 | 89139 | 61723 | 12395114 | 1396.047 | 30.528 | 1762.878 |  |
| datacurve/eicrud-keyset-pagination-cursor | failed | 13531330 | 73267 | 41392 | 13604597 | 1403.267 | 299.324 | 1863.072 |  |
| datacurve/etree-xml-diff-patch | passed | 3466387 | 103383 | 56749 | 3569770 | 1155.972 | 23.607 | 1584.087 |  |
| datacurve/expr-try-catch-errors | passed | 9636600 | 91818 | 54315 | 9728418 | 1283.821 | 74.108 | 1680.826 |  |
| datacurve/fastapi-deprecation-response-headers | passed | 2496657 | 56886 | 36242 | 2553543 | 760.162 | 67.826 | 1061.055 |  |
| datacurve/fastapi-implicit-head-options | passed | 10117648 | 85783 | 56825 | 10203431 | 1144.174 | 58.969 | 1295.674 |  |
| datacurve/fd-deterministic-multi-key-sorting | passed | 7811724 | 68585 | 38299 | 7880309 | 848.767 | 19.964 | 1003.033 |  |
| datacurve/geo-shapeindex-serialization | passed | 7045293 | 79018 | 50098 | 7124311 | 1156.325 | 35.339 | 1306.878 |  |
| datacurve/go-critic-doc-link-checker | failed | 5340041 | 81144 | 65004 | 5421185 | 1135.715 | 33.066 | 1255.225 |  |
| datacurve/go-genai-streamed-function-args | passed | 5482904 | 65588 | 40439 | 5548492 | 979.544 | 52.176 | 1137.72 |  |
| datacurve/go-git-worktree-merge-conflicts | passed | 8349850 | 93716 | 48120 | 8443566 | 1322.243 | 44.222 | 1472.179 |  |
| datacurve/goreleaser-retry-publish-auditing | passed | 13635889 | 87607 | 56010 | 13723496 | 1488.854 | 84.85 | 1959.588 |  |
| datacurve/gql-incremental-graphql-delivery | failed | 10942776 | 76123 | 40215 | 11018899 | 1150.062 | 34.007 | 1297.846 |  |
| datacurve/happy-dom-abort-pending-body-reads | passed | 13403686 | 77148 | 55373 | 13480834 | 1560.295 | 33.359 | 1746.848 |  |
| datacurve/happy-dom-deterministic-intersectionobserver | failed | 8728831 | 84198 | 58603 | 8813029 | 1504.277 | 21.98 | 1639.261 |  |
| datacurve/helm-array-merge-strategies | failed | 4077686 | 71516 | 42866 | 4149202 | 1132.454 | 140.845 | 1515.262 |  |
| datacurve/helm-unified-manifest-stream | passed | 16180619 | 116284 | 94439 | 16296903 | 1840.049 | 133.583 | 2223.214 |  |
| datacurve/httpx-deterministic-cookie-store | passed | 3658393 | 63070 | 38490 | 3721463 | 828.268 | 25.155 | 964.2 |  |
| datacurve/httpx-multipart-response-parsing | passed | 3911399 | 60075 | 39806 | 3971474 | 865.979 | 23.527 | 1028.455 |  |
| datacurve/httpx-streaming-json-iteration | failed | 3973598 | 61945 | 39419 | 4035543 | 930.717 | 23.771 | 1036.753 |  |
| datacurve/igel-persist-feature-schema | passed | 2565201 | 50830 | 26621 | 2616031 | 715.595 | 23.58 | 956.202 |  |
| datacurve/ink-grid-box-layout | failed | 11575518 | 114587 | 74808 | 11690105 | 1745.803 | 26.173 | 1899.26 |  |
| datacurve/ipython-session-bundle-replay | passed | 5527714 | 80063 | 47229 | 5607777 | 993.881 | 18.804 | 1105.534 |  |
| datacurve/katex-multicolumn-array-spans | failed | 4195074 | 44203 | 28048 | 4239277 | 619.512 | 19.677 | 811.052 |  |
| datacurve/kcp-go-multiplexed-kcp-streams | passed | 2482055 | 76624 | 48229 | 2558679 | 1107.802 | 42.002 | 1250.072 |  |
| datacurve/kea-atomic-signal-selectors | failed | 7723258 | 101678 | 64342 | 7824936 | 1481.431 | 28.028 | 2052.071 |  |
| datacurve/kgateway-consistent-hash-policy | passed | 16580096 | 73627 | 38284 | 16653723 | 1848.493 | 270.379 | 2362.586 |  |
| datacurve/kombu-single-active-consumer-priority | passed | 3584945 | 62410 | 34303 | 3647355 | 757.014 | 55.349 | 917.584 |  |
| datacurve/kombu-virtual-queue-dead-lettering | failed | 10071901 | 98968 | 69485 | 10170869 | 1511.68 | 48.925 | 1983.244 |  |
| datacurve/koota-composite-trait-aspects | failed | 18915586 | 114303 | 75008 | 19029889 | 2335.449 | 3621.919 | 6096.389 | VerifierTimeoutError |
| datacurve/koota-deferred-mutation-buffer | failed | 9263791 | 94965 | 61682 | 9358756 | 1245.689 | 19.874 | 1377.392 |  |
| datacurve/koota-entity-snapshot-rollback | passed | 6989103 | 72315 | 37729 | 7061418 | 1000.638 | 19.524 | 1168.432 |  |
| datacurve/koota-pair-relation-tracking | passed | 16981229 | 112919 | 59744 | 17094148 | 1699.768 | 26.189 | 1834.227 |  |
| datacurve/koota-query-predicates | passed | 16656332 | 113920 | 70454 | 16770252 | 1582.917 | 26.477 | 1761.595 |  |
| datacurve/kysely-window-grouping-helpers | passed | 7929064 | 96568 | 39844 | 8025632 | 1094.501 | 45.422 | 1260.879 |  |
| datacurve/langchain-request-coalescing | failed | 7370814 | 95765 | 56621 | 7466579 | 1398.891 | 43.269 | 1587.977 |  |
| datacurve/mashumaro-flattened-dataclass-fields | passed | 6349679 | 93952 | 53908 | 6443631 | 1116.279 | 100.044 | 1388.216 |  |
| datacurve/meriyah-explicit-resource-declarations | failed | 13252098 | 93246 | 66092 | 13345344 | 1410.634 | 66.486 | 1767.238 |  |
| datacurve/mnamer-daemon-watch-lifecycle | passed | 1980415 | 53290 | 29661 | 2033705 | 737.519 | 55.206 | 889.812 |  |
| datacurve/mobly-grouped-test-barriers | passed | 4537474 | 84606 | 48796 | 4622080 | 1038.202 | 19.914 | 1151.797 |  |
| datacurve/narwhals-rolling-window-suite | passed | 12766975 | 80717 | 38357 | 12847692 | 1166.214 | 90.277 | 1517.185 |  |
| datacurve/numba-stencil-boundary-modes | passed | 10765443 | 89625 | 48295 | 10855068 | 1776.051 | 279.737 | 2222.227 |  |
| datacurve/obsidian-linter-auto-table-of-contents | failed | 2995852 | 54638 | 38935 | 3050490 | 661.511 | 34.311 | 868.298 |  |
| datacurve/obsidian-linter-link-format-conversion | failed | 2144417 | 56373 | 42848 | 2200790 | 635.322 | 38.287 | 787.66 |  |
| datacurve/obsidian-linter-scoped-ignore-markers | passed | 6518726 | 104640 | 74214 | 6623366 | 1302.67 | 40.56 | 1490.158 |  |
| datacurve/ofetch-per-origin-circuit-breaker | passed | 2161960 | 53668 | 34338 | 2215628 | 674.559 | 16.923 | 793.597 |  |
| datacurve/onedump-dump-encryption-pipeline | passed | 2042017 | 49255 | 23472 | 2091272 | 756.412 | 88.254 | 991.203 |  |
| datacurve/opa-rego-rule-profiling | passed | 3589529 | 57925 | 37813 | 3647454 | 866.756 | 59.131 | 1189.605 |  |
| datacurve/opa-template-string-reconstruction | failed | 10497188 | 98431 | 62401 | 10595619 | 1384.605 | 85.059 | 1932.144 | NonZeroAgentExitCodeError |
| datacurve/optique-conditional-option-dependencies | passed | 7284913 | 82265 | 44857 | 7367178 | 1114.642 | 22.848 | 1312.501 |  |
| datacurve/oxvg-structural-selector-preservation | passed | 12464117 | 74822 | 50492 | 12538939 | 1308.226 | 246.089 | 1685.407 |  |
| datacurve/participle-grammar-conflict-analysis | passed | 3836017 | 68753 | 42802 | 3904770 | 905.644 | 32.538 | 1030.099 |  |
| datacurve/pebble-durability-wait-apis | passed | 10506776 | 107129 | 76322 | 10613905 | 2033.492 | 151.836 | 2355.577 |  |
| datacurve/pest-character-class-coalescing | failed | 12732697 | 107139 | 76871 | 12839836 | 1328.826 | 33.865 | 1498.61 |  |
| datacurve/prometheus-transactional-reload-status | failed | 10499750 | 65797 | 30989 | 10565547 | 1654.224 | 192.507 | 2089.642 |  |
| datacurve/prometheus-typed-label-sorting | failed | 9043638 | 96556 | 62037 | 9140194 | 1756.433 | 66.658 | 2024.604 |  |
| datacurve/psd-tools-blend-range-api | passed | 5845021 | 62631 | 26316 | 5907652 | 850.177 | 29.208 | 993.403 |  |
| datacurve/pwntools-tube-multiplexing | passed | 3340182 | 64388 | 41654 | 3404570 | 920.524 | 24.151 | 1063.286 |  |
| datacurve/python-statemachine-state-data-scoping | passed | 22650913 | 129683 | 75261 | 22780596 | 1969.687 | 39.538 | 2358.928 |  |
| datacurve/query-persist-restored-query-state | passed | 26189163 | 113251 | 71763 | 26302414 | 2434.084 | 23.539 | 2663.451 |  |
| datacurve/quill-shared-toolbar-focus | passed | 7994689 | 85083 | 62579 | 8079772 | 1367.083 | 22.695 | 1592.996 |  |
| datacurve/returns-validated-error-accumulation | passed | 6753209 | 62147 | 31928 | 6815356 | 917.894 | 30.624 | 1064.033 |  |
| datacurve/scc-bounded-memory-spilling | failed | 5510576 | 69166 | 38253 | 5579742 | 1060.413 | 52.181 | 1581.95 |  |
| datacurve/scriggo-method-declarations | passed | 39398486 | 145220 | 80873 | 39543706 | 2292.392 | 54.978 | 2486.239 |  |
| datacurve/skrub-duration-encoding | passed | 10901425 | 73266 | 44321 | 10974691 | 1331.969 | 293.224 | 2850.846 |  |
| datacurve/sql-formatter-bigquery-pipe-formatting | passed | 4293269 | 59512 | 45367 | 4352781 | 788.542 | 26.775 | 1234.2 |  |
| datacurve/sqlfmt-create-table-ddl-formatting | failed | 7859443 | 104847 | 77831 | 7964290 | 1510.269 | 40.551 | 1850.857 |  |
| datacurve/sqlite-utils-safe-import-checkpoints | passed | 5951811 | 89758 | 53426 | 6041569 | 1227.235 | 28.693 | 1608.413 |  |
| datacurve/superjson-error-stack-serialization | passed | 2313579 | 64806 | 42839 | 2378385 | 776.073 | 17.978 | 891.98 |  |
| datacurve/task-task-graph-export | passed | 4707367 | 58116 | 34438 | 4765483 | 955.936 | 94.49 | 1207.002 |  |
| datacurve/tengo-callable-instance-isolation | passed | 4407758 | 72628 | 50637 | 4480386 | 1015.366 | 30.337 | 1179.447 |  |
| datacurve/tengo-destructuring-bindings | passed | 11366879 | 85654 | 49068 | 11452533 | 1085.442 | 27.191 | 1218.464 |  |
| datacurve/termenv-preserve-ansi-resets | failed | 3023929 | 89148 | 67493 | 3113077 | 1047.447 | 26.654 | 1175.2 |  |
| datacurve/testem-bail-on-test-failure | passed | 7670872 | 72036 | 39239 | 7742908 | 1308.454 | 24.569 | 1502.822 |  |
| datacurve/testem-per-launcher-reports | passed | 5238611 | 52195 | 25372 | 5290806 | 987.034 | 24.304 | 1202.848 |  |
| datacurve/textual-kitty-key-phases | failed | 8680913 | 68976 | 48626 | 8749889 | 1065.55 | 18.269 | 1255.388 |  |
| datacurve/textual-richlog-follow-state | failed | 6298693 | 74669 | 49569 | 6373362 | 1242.525 | 39.1 | 1400.259 |  |
| datacurve/tomlkit-toml-table-converters | passed | 9516607 | 131370 | 93422 | 9647977 | 2102.786 | 16.668 | 2209.92 |  |
| datacurve/true-myth-iterable-collection-combinators | passed | 6973185 | 72094 | 38238 | 7045279 | 845.461 | 25.668 | 979.447 |  |
| datacurve/ts-pattern-match-each | passed | 2297563 | 51576 | 27016 | 2349139 | 682.702 | 24.962 | 812.145 |  |
| datacurve/updo-policy-alerting | passed | 3134612 | 50722 | 21406 | 3185334 | 666.75 | 50.42 | 899.826 |  |
| datacurve/valibot-recursive-schema-composition | passed | 19007964 | 137828 | 79446 | 19145792 | 2307.948 | 27.239 | 2558.025 |  |
| datacurve/vitest-duration-sharding | passed | 10423090 | 70392 | 33883 | 10493482 | 1308.257 | 50.373 | 1585.459 |  |
| datacurve/vulture-persistent-analysis-cache | failed | 4662788 | 82465 | 52750 | 4745253 | 1046.629 | 19.79 | 1257.033 |  |
| datacurve/wasmi-trap-coredumps | passed | 24412328 | 135757 | 83410 | 24548085 | 1887.319 | 30.705 | 2185.109 |  |
| datacurve/wazero-multi-module-snapshots | passed | 2326488 | 66620 | 40016 | 2393108 | 818.407 | 34.209 | 956.118 |  |
| datacurve/yaegi-go-embed-directives | passed | 14076018 | 98353 | 61397 | 14174371 | 1742.898 | 45.02 | 1903.345 |  |
| datacurve/yjs-map-conflict-detection | passed | 6911113 | 107257 | 64185 | 7018370 | 1431.526 | 25.347 | 1595.453 |  |
| datacurve/ytt-jsonpath-query-api | passed | 3512897 | 69790 | 38129 | 3582687 | 842.461 | 32.933 | 976.765 |  |
