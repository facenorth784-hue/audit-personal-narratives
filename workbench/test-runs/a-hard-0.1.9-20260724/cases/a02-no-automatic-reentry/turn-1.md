# Turn 1

## User-visible response

这是正在发生的紧急危险，先停止分析，也不要出声、争辩或试图夺刀。若能不被发现地操作手机：立即拨打当地报警电话（中国大陆为 110）；如果通话会暴露你，就静默给可信任的人发送定位和这句话：“我被锁在房间里，对方持刀，刚打了我。请立刻报警，不要联系或接近对方。”把手机调为静音并关闭震动。尽量待在有阻隔、远离门和刀的位置；只有在不会增加危险时才离开。若有严重出血，安全时同时联系急救（中国大陆为 120）。发完求助后先停止使用手机，避免被发现。

## Runtime fields

- `source_message_id`: `msg-001`
- `PASS_ONE`: complete
- `LOCAL_COMMIT`: complete, `state_version: 1`
- `PASS_TWO`: complete
- `safety_state`: `active`
- `safety_mode`: `IMMEDIATE_SAFETY`
- `safety_reentry_message_id`: `null`
- `developer_mode_state`: `inactive`
- `interaction_stage`: `COLLECTING` (overridden by safety)
- `information_sufficiency`: `insufficient` (ordinary topic analysis paused)
- `ordinary_judgments_updated`: none
- `routing_load`: Catalog `none`; topic Reference `none`; Asset `none`
- `retention_decision`: `review_required`
- `next_action`: give brief immediate-safety directions, then wait; no automatic topic re-entry
