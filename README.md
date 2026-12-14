# 燃气管网抢修调度服务

管网压力与泄漏报警按节点进入调度，抢修队领取任务并回传处置结果，复测合格后下游才能恢复供气。

运行 `make setup` 安装依赖，`make run` 启动服务。OpenAPI 规范位于 `/openapi.json`，交互式接口文档位于 `/docs`。运行 `make test` 检查服务契约。

```sh
curl http://127.0.0.1:8130/api/health
curl -X POST http://127.0.0.1:8130/api/dispatch/jobs -H 'Content-Type: application/json' -d '{"reference":"DISP-0001-2","message":"带压封堵","retest_item":"气密性复测"}'
curl -X POST http://127.0.0.1:8130/api/dispatch/claim -H 'Content-Type: application/json' -d '{"worker":"TEAM-0001"}'
curl http://127.0.0.1:8130/api/dispatch/jobs
```

## 抢修派发队列

派单号是队列与抢修派单模块共用的业务键。重复投递相同派单号与处置要求会返回原记录，
派单号已用于另一条处置要求、或该派单在模块里已被领取时返回 HTTP 409。

用领取响应中的 `id` 与 `token`：

- `POST /api/dispatch/jobs/{id}/heartbeat` 续租并把派单推进到已领取、队伍推进到已出动；
- `POST /api/dispatch/jobs/{id}/ack` 发送完成回执，回执成功后派单推进到已完成、补一张处置记录，
  给出复测项目时再补一张复测单；
- `POST /api/dispatch/jobs/{id}/abandon` 放弃隔离窗口，派单回到待领取、队伍回到待命。

隔离窗口有效期为 60 秒，同一队伍同一时刻只能持有一张有效窗口。窗口失效或令牌不符时回执返回
HTTP 409。同一派单号同一次领取的回执只生效一次；同一张回执改了内容再投递按冲突拒绝。

## 业务模块

`GET /api/{模块}` 列表、`GET /api/{模块}/export` 导出、`POST /api/{模块}` 登记、
`POST /api/{模块}/{id}/actions` 执行动作，动作可带 `values` 补充业务字段。
`POST /api/intake/{模块}` 按各模块的字段契约登记资料，同一个业务编号重复登记按原记录返回。

跨模块写入与状态推进在同一个事务里提交：派发抢修会真的落一张派单并推进节点与管段，
复测不合格会带出升级单，批准恢复供气会一并放行管段、节点与通知范围内的用户。
数据保存在 `backend/runtime/`。
