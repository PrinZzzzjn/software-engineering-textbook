import re

import pytest

import rollout_style


def test_example_renders_three_sections():
    md = rollout_style.render_practice('6', rollout_style.EXAMPLE_PRACTICE)
    for sec in rollout_style.PRACTICE_SECTIONS:
        assert sec in md
    assert md.startswith('## ◆ 实训 6-1：')
    assert '| 待定的问题 | 本实训的选择 | 其他做法的不足 |' in md
    assert '实现要点：' in md
    assert '① ' in md
    assert '完成标志：' in md
    assert '常见偏差' not in md
    assert '课后扩展' not in md


def test_steps_do_not_use_markdown_ordered_lists():
    md = rollout_style.render_practice('6', rollout_style.EXAMPLE_PRACTICE)
    assert not re.search(r'^\s+\d\. ', md, re.M)


def test_example_avoids_second_person_and_chapter_frames():
    md = rollout_style.render_practice('6', rollout_style.EXAMPLE_PRACTICE)
    core = md.split('### 二、实施步骤')[0]
    assert not re.search(r'你|本章|下一章|上一章|第\s*\d+\s*章', core)


def test_legacy_data_is_rejected():
    legacy = rollout_style.DATA['09']['practice']
    with pytest.raises(ValueError):
        rollout_style.render_practice('9', legacy, '09')
