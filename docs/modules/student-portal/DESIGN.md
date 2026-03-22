# 学生端一期设计（开发版）

本文只覆盖一期明确范围，不包含标注为 `（一期不做）` 与 `（待确认）` 的内容。

## 1. 一期业务目标

1. 让学生完成从“看课 -> 预约 -> 到课 -> 查看积分”的闭环
2. 提供每日签到与分享能力，支撑积分增长链路
3. 保证学生端数据口径与老师端、后台一致

## 2. 一期功能范围

1. 身份信息（可编辑）
2. 课时信息（列表与详情）
3. 预约（创建）
4. 积分记录（余额、流水）
5. 签到（每日一次）
6. 分享（可追溯记录）

## 3. 信息架构（页面）

1. 学生首页
2. 课时列表页
3. 课时详情页
4. 预约记录页
5. 积分中心页
6. 签到页
7. 分享记录页
8. 个人信息页

## 4. 页面核心交互

### 4.1 学生首页

1. 展示今日课时、下一节课、签到入口、积分余额
2. 提供快捷入口：课时、预约、积分、分享

### 4.2 课时列表/详情

1. 按状态展示：待开课、上课中、已完结、已销课
2. 详情展示老师、时间、教材单元、预约状态
3. 支持在可预约状态下执行预约/取消

### 4.3 预约

1. 预约前校验：输入预约日期/时间/学科后，由系统匹配已有课时；无可匹配课时时自动创建待排课课时
2. 预约前校验：课时可预约、未重复预约、同学科时间不冲突
3. 预约结果立即反馈并刷新课时剩余名额

### 4.4 积分中心

1. 显示当前积分余额
2. 显示积分流水（来源、变化值、时间、备注）
3. 支持按时间范围过滤

### 4.5 签到

1. 每日最多签到一次
2. 签到成功后新增一条积分流水
3. 当日已签到时返回明确提示

### 4.6 分享

1. 记录分享行为（分享目标、时间、来源页面）
2. 分享成功固定奖励 +1000 积分（后续可配置化）
3. 前端只展示分享成功与记录状态
4. 同一手机号全局只允许分享一次

## 5. 关键业务规则

1. 课时状态以统一状态机为准，不允许学生端自行推断
2. 已开始或已结束课时不可新预约
3. 每个学生对同一课时最多一条有效预约
4. 签到按自然日限制一次（以系统时区为准）
5. 积分余额 = 历史积分流水累加值（以后端返回为准）
6. 分享记录必须可追溯到学生与课时/页面上下文
7. 课时/首页统计按学生维度隔离，不使用全局口径
8. 分享手机号在全局范围唯一

## 6. 数据模型（学生端视图模型）

### 6.1 StudentProfile

1. `student_id`
2. `name`
3. `phone`
4. `nickname`
5. `avatar_url`
6. `grade`
7. `gender`
8. `hobbies`
9. `school_name`

### 6.2 ClassSession

1. `session_id`
2. `course_id`
3. `teacher_name`
4. `start_time`
5. `end_time`
6. `status`（PENDING/IN_CLASS/FINISHED/CLOSED）
7. `capacity`
8. `reserved_count`
9. `reservation_status`

### 6.3 Reservation

1. `reservation_id`
2. `student_id`
3. `session_id`
4. `status`（RESERVED/CANCELLED/ATTENDED/MISSED）
5. `created_at`
6. `cancelled_at`

### 6.4 PointsAccount

1. `student_id`
2. `balance`
3. `updated_at`

### 6.5 PointsLedgerItem

1. `ledger_id`
2. `student_id`
3. `event_type`（SIGN_IN/SHARE/CLASS_REWARD/REDEEM）
4. `delta`
5. `balance_after`
6. `occurred_at`
7. `remark`

### 6.6 SignInRecord

1. `record_id`
2. `student_id`
3. `sign_date`
4. `points_awarded`
5. `created_at`

### 6.7 ShareRecord

1. `record_id`
2. `student_id`
3. `target_type`
4. `target_id`
5. `target_phone`（用于全局去重）
5. `shared_at`

## 7. API 草案（一期）

### 7.1 学生与首页

1. `GET /api/v1/student/profile`
2. `GET /api/v1/student/home`

### 7.2 课时与预约

1. `GET /api/v1/student/sessions`
2. `GET /api/v1/student/sessions/{session_id}`
3. `POST /api/v1/student/reservations`
4. `GET /api/v1/student/reservations`

说明：后端保留取消预约兼容接口，但学生端一期页面不开放取消入口。

### 7.3 积分与签到分享

1. `GET /api/v1/student/points/account`
2. `GET /api/v1/student/points/ledger`
3. `POST /api/v1/student/sign-in`
4. `POST /api/v1/student/shares`
5. `GET /api/v1/student/shares`

## 8. 事件与积分口径

1. `SIGN_IN_SUCCESS`：签到成功，写积分流水（正向）
2. `SHARE_RECORDED`：分享成功，固定发放 +1000 积分
3. `CLASS_CLOSED_REWARD`：销课后发放课时奖励积分
4. `REDEEM_SUCCESS`：兑换成功，写积分流水（负向）

## 9. 非功能要求（一期）

1. 所有写操作建议传幂等键（避免重复提交）
2. 关键动作记录操作日志（预约、签到、分享）
3. 列表接口默认分页
4. 所有时间字段统一返回 ISO 8601
5. 错误码统一并可前端映射提示文案

## 10. 不在本文范围

1. 学习统计报告
2. 评价系统相关能力
3. 复杂游戏化玩法
4. 标注为 `（一期不做）` 或 `（待确认）` 的任何需求
