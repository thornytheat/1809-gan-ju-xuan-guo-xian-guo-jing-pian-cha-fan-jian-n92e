# 柑橘选果线果径偏差返拣

返拣称重按工位和果径跨档风险排序，混品种单暂不进入排班。 工作台面向水果合作社包装班长，处理分级返拣单和预约返拣称重。

```sh
docker compose up --build -d
docker compose exec -T app pytest -q
```

工作台 `http://localhost:18208`。按分区筛选，点选记录可展开四项实测、修订链、模型的局部响应与滚筒间距/皮带速度试调建议。重算容量后导出对账 CSV，签发回执留存在本地数据卷。接口说明位于 `/docs`。

```sh
docker compose exec -T app python -m citralign.cli evidence
docker compose exec -T app python -m citralign.cli compare --capacity 0
docker compose exec -T app python -m citralign.cli trial CIT-00273
docker compose down
```

[使用手册](docs/OPERATIONS.md) · [字段和算法](docs/SPEC.md) · [模块和陷阱](docs/DEPTH.md)
