# 简报窗 · 独立媒体导读转化预估

折岸通讯的六人编辑部每天发晨刊，通过首位导读把读者带到免费订阅页。以前编辑从渠道导出曝光、点击和订阅表，再手算转化。重复回调会抬高事件数，未满观察窗的点击会拉低当日估计，老读者与新访客混在一起会模糊分群差异。简报窗接收三类关联事件，等观察窗完成后计算每组转化概率，把可追溯的审核结果交给发刊运营。

## 运行

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl http://127.0.0.1:18395/health
```

| 组件 | 地址或职责 |
|---|---|
| Nginx 网关 | `127.0.0.1:18395`，提供 API 代理 |
| Python 3.11.2 / FastAPI | `127.0.0.1:19395`，提供 API 和 `GET /openapi.json` |
| PostgreSQL 16 | `127.0.0.1:17895`，存储素材、事件和预估 |
| Python worker | 运行截点回放与分群预估 |
| Redis 7 | 维护 worker 心跳 |

Docker 安装依赖见 `backend/requirements.txt`。使用宿主机已有 PostgreSQL、Redis 时，从 `backend` 安装依赖后运行 `uvicorn main:app --reload`。数据库连接为 `DATABASE_URL`，Redis 为 `REDIS_URL`，项目命名空间为 `PROJECT_ID`。可用 `GATEWAY_PORT`、`BACKEND_PORT`、`DB_PORT` 调整宿主端口。演示数据由 `SEED_DEMO=true` 默认导入，真实环境可关闭并替换 `JWT_SECRET` 和数据库口令。业务代码在 `backend/domain`，迁移在 `backend/migrations`。许可证见 `LICENSE`。

| 账号 | 演示密码 | 可执行操作 |
|---|---|---|
| viewer | `viewer-wangxu-demo` | 查看导读位、文案、事件总量和预测 |
| operator | `operator-wangxu-demo` | 登记候选文案、录入回调、提交截点预估 |
| admin | `admin-wangxu-demo` | 登记导读位、审核预测并切换现用文案 |

先提交 `POST /auth/login` JSON `{"username":"viewer","password":"viewer-wangxu-demo"}`，后续请求以 Bearer JWT 携带 `access_token`。事件键按事件类型唯一，同键同内容可重放，不同内容返回 409。订阅指向点击，点击指向曝光；归因使用曝光的导读位、创意和读者分群。

## 演示工作剧本

1. 11 月 28 日 08:00 UTC，启用 `lead-window`，现用文案 `week-summary` 对照候选 `guide-opening`。
2. 08:10–08:12，渠道回传两组点击。观察点击窗口为曝光后 2 小时，订阅窗口为点击后 24 小时。
3. 11 月 29 日 08:05，编辑回传重复记录时通过 `POST /brief/events/exposures` 重放，并确认找不到父曝光的点击被拒。
4. 08:05，编辑提交截点预测。主管看到成熟点击为零，选择记录不同意，导读位继续保留 `week-summary`。
5. 11 月 30 日 10:00，编辑提交新截点。每个读者分群有 4 次完整曝光，候选有 3 次点击，2 次在窗口内转成订阅，另一次在 29 小时后订阅。
6. 10:20，主管比较 `GET /brief/forecasts/{id}` 的四组数据并批准。运营读取导读位素材，按新的唯一 `featured` 文案发布晨刊。

## 估计口径

截点回放要求曝光的 2 小时可点击窗口已经结束，且仅计窗口内点击。CVR 分母只用转化观察窗已结束的点击，订阅早于点击或点击早于曝光会拒绝入库。事件按真实时点回放，候选/对照与 guest/member 分别用 Beta(1,9) 平滑 CTR，Beta(1,4) 平滑 CVR。后验均值分别为 `(clicks+1)/(impressions+10)`、`(on_time_subscriptions+1)/(mature_clicks+5)`。组间比较量是两种读者 CTR×CVR 的等权均值。worker 单条聚合语句读取一致事件快照，并把分子、分母和后验显示在预测中。补发的历史事件会纳入之后新计算的预估，已计算结果保持可追溯。

### 迟到补报与作废重算

- 事件表带有 `received_at` 收妥时间，预估排队时写入 `queued_at` 水位；本次计算只使用该水位之前已收妥的事件，排队后才到的记录不会改动这条预估的旧结果。
- 新事件经既有 `/brief/events/*` 接口收妥（同键同内容重放不触发），并在同一事务内与该导读位全部 `queued/estimated` 预估的计数做前后对比。只要任一 arm×分群桶的曝光、点击、成熟点击或转化计数发生变化，这些未审核预估立即置为 `voided`（记录 `voided_at`、`void_reason` 与 `replaced_by_id`），并按**原观测截点、同一对文案**创建重算预估（`supersedes_id` 指回旧预估）并入队；重算水位取补报事务时刻，因此结果包含本次补报。
- 窗外订阅（事件时间落在转化窗之外）照常入库，且不改变任何计数，预估不被作废、审核照常。
- 补报作废与审核批准通过导读位级咨询锁和预估行锁串行化：有效补报先提交时，旧预估已是 `voided`，批准返回 409 且现用文案不换；批准先提交时换版生效，已审核预估及其 `forecast_segments` 概率与审核依据原样保留，之后到达的补报不作废它。并发锁冲突由写事务整体重试兜底。
- `GET /brief/forecasts/{id}` 对 `voided` 预估仍返回当时的四组计数与后验，`supersedes_id/replaced_by_id` 可串联整条重算链。协议由 `backend/migrations/040_late_supplements.sql` 落地，`ForecastStatus` 同步增加 `voided`。

默认每组至少 3 次完整曝光和 2 次成熟点击，预测提升且对照仍是现用文案才允许批准。同批演示数据可用相同截点重算复验。状态 `test / featured` 与分群 `guest / member` 出现在 `domain/contracts.py`、`010_placements.sql`、`020_engagement_events.sql` 与模型服务。预测状态在 `030_forecast_decisions.sql` 和 `domain/contracts.py` 同步定义。
