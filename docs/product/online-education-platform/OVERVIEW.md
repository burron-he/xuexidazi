# 在线教育平台一期（PC版）总览

当前产品结构以 [在线教育平台一期（PC版）.xmind](/Users/hejianglong/Documents/工作资料/八润科技/在线教育平台一期（PC版）.xmind) 为准。

## 1. 平台一级模块

1. 后台管理
2. AI系统
3. 老师端
4. 学生端
5. 积分系统
6. 评价系统（一期不做）

## 2. 一期范围（明确）

一期上线只做：

1. 后台：学生/老师/教材/教案审核/积分商城管理
2. AI：上传、OpenCV、OCR、content_gate、生成、审核、落库
3. 老师端：备课、授课信息创建与列表、上课下课、销课明细
4. 学生端：课时信息、预约、积分记录、签到、分享
5. 积分系统：商品列表、兑换、发货信息维护

不做（一期冻结）：

1. 全量统计图表
2. 评价系统
3. 学习统计报告
4. 小游戏/复杂差异化玩法

## 3. AI 系统在平台中的定位

AI 系统是“教材理解与内容生成中台”，供后台/老师端/学生端消费。

输出核心字段：

1. `subject/grade/edition/unit`
2. `course_content`
3. `knowledge`
4. `explanation`
5. `exercise`
6. `answer`
7. `english_words`（英语场景）

## 4. 模块边界（避免互相污染）

1. AI 数据放 `edu_ai`
2. 积分数据放独立子域（建议 `edu_points`）
3. 教务核心数据放独立子域（建议 `edu_core`）
4. API 路径必须带模块前缀：`/api/v1/<module>/...`

## 5. 可行性结论

平台一期整体可行，关键是“范围控制 + 状态机统一 + 数据口径统一”。

详细分析见：
- [FEASIBILITY.md](/Users/hejianglong/xuexidazi/docs/product/online-education-platform/FEASIBILITY.md)

## 6. 相关模块文档

1. [AI 系统](/Users/hejianglong/xuexidazi/docs/modules/ai-system/README.md)
2. [老师端](/Users/hejianglong/xuexidazi/docs/modules/teacher-portal/README.md)
3. [学生端](/Users/hejianglong/xuexidazi/docs/modules/student-portal/README.md)
4. [后台管理](/Users/hejianglong/xuexidazi/docs/modules/admin-console/README.md)
5. [积分系统](/Users/hejianglong/xuexidazi/docs/modules/points-system/README.md)
6. [评价系统](/Users/hejianglong/xuexidazi/docs/modules/review-system/README.md)
