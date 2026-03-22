INSERT INTO edu_core.student_profile (student_id, name, phone, nickname, grade, gender, hobbies, school_name)
VALUES (10001, '张三', '13800005678', '小团子', '三年级', '男', '阅读、羽毛球', '实验小学')
ON CONFLICT (student_id) DO UPDATE
SET name = EXCLUDED.name,
    phone = EXCLUDED.phone,
    nickname = EXCLUDED.nickname,
    grade = EXCLUDED.grade,
    gender = EXCLUDED.gender,
    hobbies = EXCLUDED.hobbies,
    school_name = EXCLUDED.school_name,
    updated_at = NOW();

INSERT INTO edu_points.points_account (student_id, balance)
VALUES (10001, 20)
ON CONFLICT (student_id) DO UPDATE
SET balance = EXCLUDED.balance,
    updated_at = NOW();

INSERT INTO edu_core.class_session (
    student_id,
    course_id,
    teacher_name,
    start_time,
    end_time,
    status,
    capacity,
    reserved_count,
    subject,
    grade,
    edition,
    unit
)
VALUES
    (10001, 2001, '李老师', NOW() + INTERVAL '2 hours', NOW() + INTERVAL '3 hours', 'PENDING', 30, 0, '数学', '三年级', '人教版', '第一单元'),
    (10001, 2002, '王老师', NOW() + INTERVAL '1 day', NOW() + INTERVAL '1 day 1 hour', 'PENDING', 25, 0, '英语', '三年级', '人教版', '第二单元'),
    (10001, 2003, '赵老师', NOW() - INTERVAL '2 hours', NOW() - INTERVAL '1 hours', 'FINISHED', 20, 0, '语文', '三年级', '人教版', '第三单元')
ON CONFLICT DO NOTHING;
