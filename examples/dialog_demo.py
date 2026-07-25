"""Dialog demo: a tiny host application that uses :class:`GraphEditorDialog`.

Click the button to open the graph editor in a modal ``QDialog``. When the
dialog is accepted, the resulting wiring (the same dict shape as
``GraphEditor.get_result()``) is dumped as pretty-printed JSON into the
read-only textarea. Edit the JSON in the textarea and click the button
again to reopen the dialog with those links already drawn from the Start
node to the rest of the workflow.
"""

from __future__ import annotations

import json
import sys

from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from comfy_graph_bind import EditorConfig, GraphEditorDialog, StartOutputConfig


class DialogHostWindow(QMainWindow):
    def __init__(self, workflow_path: str) -> None:
        super().__init__()
        self._workflow_path = workflow_path
        self.setWindowTitle("comfy_graph_bind — dialog demo")
        self.resize(900, 600)

        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        self._button = QPushButton("Open graph editor…", central)
        self._button.clicked.connect(self._on_open)
        layout.addWidget(self._button)

        self._textarea = QPlainTextEdit(central)
        self._textarea.setPlaceholderText(
            "Click the button to open the graph editor.\n"
            "The result will be dumped here as JSON.\n"
            "Edit it freely; the next open will preload those links."
        )
        self._textarea.setReadOnly(False)
        font = self._textarea.font()
        font.setFamily("monospace")
        self._textarea.setFont(font)
        layout.addWidget(self._textarea, 1)

    def _config(self) -> EditorConfig:
        return EditorConfig(
            workflow_name=self._workflow_path.rsplit("/", 1)[-1],
            start_node_title="Krita",
            start_outputs=[
                StartOutputConfig("prompt", "STRING", required=True),
                StartOutputConfig("negative", "STRING"),
                StartOutputConfig("seed", "INT", required=True),
                StartOutputConfig("image", "IMAGE"),
            ],
        )

    def _on_open(self) -> None:
        initial = self._parse_textarea()
        if initial is None and self._textarea.toPlainText().strip():
            return
        with open(self._workflow_path) as f:
            raw_api = json.load(f)
        dialog = GraphEditorDialog.from_api_workflow(
            raw_api,
            self._config(),
            initial_result=initial,
            parent=self,
        )
        dialog.exec_()
        result = dialog.editor_result()
        if result is not None:
            self._textarea.setPlainText(json.dumps(result, indent=2))

    def _parse_textarea(self) -> dict | None:
        text = self._textarea.toPlainText().strip()
        if not text:
            return None
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            QMessageBox.critical(
                self,
                "Invalid JSON",
                f"The textarea does not contain valid JSON:\n\n{exc}",
            )
            return None
        if not isinstance(data, dict):
            QMessageBox.critical(
                self,
                "Invalid JSON",
                "Expected a JSON object at the top level.",
            )
            return None
        return data


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: python dialog_demo.py path/to/workflow.json", file=sys.stderr)
        return 1
    app = QApplication.instance() or QApplication(argv)
    window = DialogHostWindow(argv[1])
    window.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
