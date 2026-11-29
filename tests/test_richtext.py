"""Оформление ответов Mico AI: звёздочки и подчёркивания превращаются в жирный, курсив и т.д., HTML от модели не проходит."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ui.richtext import rich_html as R  # noqa: E402


def check(cond, msg):
    assert cond, msg


check(R("**жирный**") == "<b>жирный</b>", "жирный")
check(R("*курсив*") == "<i>курсив</i>", "курсив")
check(R("_курсив_") == "<i>курсив</i>", "курсив через подчёркивание")
check(R("__подчёркнутый__") == "<u>подчёркнутый</u>", "подчёркнутый")
check(R("~~зачёркнутый~~") == "<s>зачёркнутый</s>", "зачёркнутый")
check("`print(1)`" not in R("`print(1)`") and "monospace" in R("`print(1)`"), "моноширинный")
check("▍" in R("> цитата"), "цитата")
check(R("***важно***") == "<b><i>важно</i></b>", "жирный курсив")
check("<script" not in R("<script>x</script>") and "&lt;script" in R("<script>x</script>"), "HTML экранируется")
check("<br>" in R("а\nб"), "переносы")
check("2*3*4" in R("2*3*4"), "математика со звёздочками не ломается")
check("snake_case_name" in R("snake_case_name"), "подчёркивание внутри слова не курсив")
check("*" not in R("**a** и *b*").replace("*", "", 0) or "**" not in R("**a** и *b*"), "звёздочки съедаются")
print("test_richtext: все проверки прошли")
