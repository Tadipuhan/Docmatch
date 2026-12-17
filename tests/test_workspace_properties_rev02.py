from pathlib import Path
import ast

def test_seamless_splitter():
    source=(Path(__file__).resolve().parents[1]/'src/docmatch_app/ui/template_studio/workspace_window.py').read_text()
    ast.parse(source)
    assert 'QSplitter::handle { background:transparent; border:0; }' in source
    assert 'QSplitter::handle { background:#D8DADF;' not in source
    for orientation, edge in [('horizontal','left'),('vertical','top')]:
        assert f'QSplitter::handle:{orientation}:hover' in source
        assert f'QSplitter::handle:{orientation}:pressed' in source
        assert f'border-{edge}:1px solid #B87983' in source
    assert source.count('setHandleWidth(5)') == 3
