"""Apply only the RC4 report assertion changes to the current qa_ui.py."""
import ast
import re
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else 'qa_ui.py')
raw = path.read_bytes()
source = raw.decode('utf-8-sig')
ast.parse(source)
changes = {
    '통증 정도: 미입력': (2, ["self.assertNotIn('통증 정도: 미입력', self.report())", "self.assertNotRegex(self.report(), r'통증 정도: \\d+/10점')", "self.assertIn('통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음', self.report())", "self.assertIn('통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음', self.report().split('병원 전달용 텍스트', 1)[1])"]),
    '통증 상세: 미입력': (1, ["self.assertNotIn('통증 상세:', self.report())", "self.assertNotIn('언제부터 아팠나요?: 오늘', self.report())", "self.assertNotIn('한 번 아플 때 얼마나 지속되나요?: 수분', self.report())", "self.assertNotIn('가장 아픈 위치: 복부', self.report())"]),
}
updated = source
for old, (count, lines) in changes.items():
    pattern = r"(?m)^([ \t]*)" + re.escape(f"self.assertIn('- {old}', self.report())") + r'(?=\r?$)'
    newline = '\r\n' if '\r\n' in source else '\n'
    updated, actual = re.subn(pattern, lambda m: newline.join(m[1] + line for line in lines), updated)
    if actual != count:
        raise SystemExit(f'Expected {count} assertions for {old}, found {actual}; no file changed.')
ast.parse(updated)
assert [n.name for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef)] == [n.name for n in ast.walk(ast.parse(updated)) if isinstance(n, ast.FunctionDef)]
path.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + updated.encode('utf-8'))
print('RC4 UI assertions patched; AST passed. Run python qa_ui.py.')
