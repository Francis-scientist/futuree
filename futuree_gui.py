"""Tkinter editor for the Futuree language."""

from __future__ import annotations

import io
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from futuree_lang import Compiler, Parser, VirtualMachine, tokenize
from futuree_lang.errors import FutureeError


THEME = {
    "bg": "#071a2d",
    "panel": "#0d1f33",
    "panel_alt": "#12263f",
    "toolbar": "#15283f",
    "toolbar_border": "#2a4567",
    "text": "#dce7ff",
    "muted": "#7f9bb5",
    "accent": "#5ad1a4",
    "accent_dark": "#3ba77d",
    "warning": "#f2c14e",
    "danger": "#ff7b7b",
    "line": "#192d44",
    "shadow": "#060d19",
}


class FutureeIDE:
    """Simple IDE inspired by the provided mock-up."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.file_path: Path | None = None
        self._build_ui()
        self._bind_shortcuts()
        self._load_example()

    def _build_ui(self) -> None:
        self.root.title("Untitled - Futuree IDE")
        self.root.geometry("1100x760")
        self.root.minsize(900, 620)
        self.root.configure(bg=THEME["bg"])

        toolbar = tk.Frame(self.root, bg=THEME["toolbar"], height=42, bd=0)
        toolbar.pack(fill="x", side="top")
        toolbar.pack_propagate(False)

        buttons = [
            ("New", self._new_file),
            ("Open", self._open_file),
            ("Save", self._save_file),
            ("Run", self._run_program),
            ("Clear Output", self._clear_output),
            ("Examples", self._choose_example),
            ("Guide", self._show_guide),
        ]

        for label, command in buttons:
            button = tk.Button(
                toolbar,
                text=label,
                command=command,
                bg=THEME["toolbar"],
                fg=THEME["text"],
                activebackground=THEME["panel_alt"],
                activeforeground=THEME["text"],
                bd=0,
                highlightthickness=0,
                padx=12,
                pady=7,
                font=("Segoe UI", 10, "bold"),
                cursor="hand2",
            )
            if label == "Run":
                button.configure(bg="#2d8b5d", activebackground="#3aa876")
            elif label == "Clear Output":
                button.configure(bg="#233b57", activebackground="#2d4d6d")
            button.pack(side="left", padx=(6, 0), pady=(7, 0))

        paned = tk.PanedWindow(self.root, orient="vertical", bg=THEME["bg"], sashwidth=4)
        paned.pack(fill="both", expand=True, padx=8, pady=8)

        editor_panel = tk.Frame(paned, bg=THEME["bg"])
        line_frame = tk.Frame(editor_panel, bg=THEME["line"], width=52)
        line_frame.pack(side="left", fill="y")
        self.line_numbers = tk.Text(
            line_frame,
            width=4,
            bg=THEME["line"],
            fg=THEME["muted"],
            borderwidth=0,
            padx=10,
            pady=10,
            font=("Consolas", 13),
            state="disabled",
            wrap="none",
            highlightthickness=0,
        )
        self.line_numbers.pack(fill="y")

        self.editor = tk.Text(
            editor_panel,
            bg="#0c1c2d",
            fg=THEME["text"],
            insertbackground=THEME["text"],
            wrap="none",
            borderwidth=0,
            font=("Consolas", 13),
            tabs=("4",),
            undo=True,
            padx=14,
            pady=12,
        )
        self.editor.pack(side="left", fill="both", expand=True)

        editor_scroll = tk.Scrollbar(editor_panel, orient="vertical", command=self.editor.yview)
        editor_scroll.pack(side="right", fill="y")
        self.editor.config(yscrollcommand=editor_scroll.set)

        self.editor_xscroll = tk.Scrollbar(editor_panel, orient="horizontal", command=self.editor.xview)
        self.editor_xscroll.pack(side="bottom", fill="x")
        self.editor.config(xscrollcommand=self.editor_xscroll.set)

        self.editor.tag_configure("keyword", foreground="#68d5a8")
        self.editor.tag_configure("string", foreground="#f5c778")
        self.editor.tag_configure("number", foreground="#f4b3ff")
        self.editor.tag_configure("type", foreground="#96d7ff")
        self.editor.tag_configure("comment", foreground="#5d7d98")

        self.output_frame = tk.Frame(paned, bg=THEME["panel"], bd=1, relief="flat")
        self.output_header = tk.Label(
            self.output_frame,
            text="OUTPUT",
            bg=THEME["panel"],
            fg=THEME["muted"],
            anchor="w",
            padx=12,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        )
        self.output_header.pack(fill="x")

        self.output = tk.Text(
            self.output_frame,
            height=11,
            bg="#071b2d",
            fg=THEME["text"],
            borderwidth=0,
            wrap="word",
            font=("Consolas", 12),
            padx=12,
            pady=10,
            state="disabled",
        )
        self.output.pack(fill="both", expand=True)

        output_scroll = tk.Scrollbar(self.output_frame, orient="vertical", command=self.output.yview)
        output_scroll.pack(side="right", fill="y")
        self.output.config(yscrollcommand=output_scroll.set)

        paned.add(editor_panel, stretch="always")
        paned.add(self.output_frame, stretch="never")

        self.root.update_idletasks()
        self._sync_line_numbers()

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-s>", lambda event: self._save_file())
        self.root.bind("<Control-o>", lambda event: self._open_file())
        self.root.bind("<Control-r>", lambda event: self._run_program())
        self.editor.bind("<KeyRelease>", self._on_editor_change)
        self.editor.bind("<Configure>", self._on_editor_change)

    def _on_editor_change(self, event=None) -> None:
        self._highlight_syntax()
        self._sync_line_numbers()

    def _sync_line_numbers(self) -> None:
        text = self.editor.get("1.0", "end")
        total_lines = max(1, text.count("\n") + 1)
        line_numbers = "\n".join(str(index) for index in range(1, total_lines + 1)) + "\n"
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", line_numbers)
        self.line_numbers.configure(state="disabled")
        self.line_numbers.yview_moveto(self.editor.yview()[0])

    def _highlight_syntax(self) -> None:
        self.editor.tag_remove("keyword", "1.0", "end")
        self.editor.tag_remove("string", "1.0", "end")
        self.editor.tag_remove("number", "1.0", "end")
        self.editor.tag_remove("type", "1.0", "end")
        self.editor.tag_remove("comment", "1.0", "end")

        source = self.editor.get("1.0", "end-1c")
        if not source:
            return

        patterns = [
            (r"\b(?:int|doub|verify|display|code)\b", "keyword"),
            (r"\b(?:true|false)\b", "type"),
            (r"\b\d+(?:\.\d+)?\b", "number"),
            (r'"(?:\\.|[^"\\])*"', "string"),
            (r"@([A-Za-z_][A-Za-z0-9_]*)", "type"),
        ]

        for pattern, tag in patterns:
            for match in re.finditer(pattern, source):
                start = f"1.0+{match.start()}c"
                end = f"1.0+{match.end()}c"
                self.editor.tag_add(tag, start, end)

    def _write_output(self, text: str, clear: bool = False) -> None:
        self.output.configure(state="normal")
        if clear:
            self.output.delete("1.0", "end")
        self.output.insert("end", text)
        self.output.see("end")
        self.output.configure(state="disabled")

    def _new_file(self) -> None:
        self.file_path = None
        self.editor.delete("1.0", "end")
        self.root.title("Untitled - Futuree IDE")
        self._write_output("New file created.\n", clear=True)

    def _open_file(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Open Futuree file",
            filetypes=[("Futuree files", "*.futuree"), ("All files", "*.*")],
        )
        if not file_path:
            return
        self.file_path = Path(file_path)
        text = self.file_path.read_text(encoding="utf-8")
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.root.title(f"{self.file_path.name} - Futuree IDE")
        self._write_output(f"Opened {self.file_path}\n", clear=True)
        self._highlight_syntax()

    def _save_file(self) -> None:
        if self.file_path is None:
            return self._save_as_file()
        self.file_path.write_text(self.editor.get("1.0", "end"), encoding="utf-8")
        self._write_output(f"Saved {self.file_path}\n", clear=True)
        self.root.title(f"{self.file_path.name} - Futuree IDE")
        return None

    def _save_as_file(self) -> None:
        file_path = filedialog.asksaveasfilename(
            title="Save Futuree file",
            defaultextension=".futuree",
            filetypes=[("Futuree files", "*.futuree"), ("All files", "*.*")],
        )
        if not file_path:
            return None
        self.file_path = Path(file_path)
        self.file_path.write_text(self.editor.get("1.0", "end"), encoding="utf-8")
        self.root.title(f"{self.file_path.name} - Futuree IDE")
        self._write_output(f"Saved as {self.file_path}\n", clear=True)
        return None

    def _compile_source(self, source: str):
        tokens = tokenize(source)
        statements = Parser(tokens).parse()
        instructions = Compiler().compile(statements)
        return instructions

    @staticmethod
    def _input_prompt_from_output(output: io.StringIO) -> str:
        displayed_lines = output.getvalue().splitlines()
        if displayed_lines and displayed_lines[-1].strip():
            return displayed_lines[-1].strip()
        return "Enter a value:"

    def _run_program(self) -> None:
        source = self.editor.get("1.0", "end")
        if not source.strip():
            self._write_output("Nothing to run.\n", clear=True)
            return

        self._write_output("Running...\n", clear=True)
        self.root.update_idletasks()

        try:
            instructions = self._compile_source(source)
            output_buffer = io.StringIO()

            def prompt_for_input() -> str:
                user_input = simpledialog.askstring(
                    "Futuree input",
                    self._input_prompt_from_output(output_buffer),
                    parent=self.root,
                )
                if user_input is None:
                    return ""
                output_buffer.write(f"{user_input}\n")
                return user_input

            VirtualMachine(input_fn=prompt_for_input, output=output_buffer).run(instructions)
            result = output_buffer.getvalue()
            separator = "" if not result or result.endswith("\n") else "\n"
            self._write_output(
                f"{result}{separator}✓ Finished in {len(instructions)} instruction(s).\n"
            )
        except FutureeError as exc:
            self._write_output(f"✗ {exc}\n")
        except Exception as exc:  # pragma: no cover - defensive GUI guard
            self._write_output(f"✗ Unexpected error: {exc}\n")

    def _clear_output(self) -> None:
        self._write_output("", clear=True)

    def _show_guide(self) -> None:
        guide = Path(__file__).with_name("README.md")
        if guide.exists():
            window = tk.Toplevel(self.root)
            window.title("Futuree Language Guide")
            window.geometry("760x640")
            window.configure(bg=THEME["bg"])

            frame = tk.Frame(window, bg=THEME["bg"])
            frame.pack(fill="both", expand=True, padx=12, pady=12)
            guide_text = tk.Text(
                frame,
                wrap="word",
                bg="#0c1c2d",
                fg=THEME["text"],
                borderwidth=0,
                font=("Segoe UI", 11),
                padx=16,
                pady=14,
                state="normal",
            )
            scrollbar = tk.Scrollbar(frame, orient="vertical", command=guide_text.yview)
            guide_text.configure(yscrollcommand=scrollbar.set)
            guide_text.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            guide_text.tag_configure(
                "heading", foreground=THEME["accent"], font=("Segoe UI", 16, "bold"),
                spacing1=10, spacing3=5,
            )
            guide_text.tag_configure(
                "subheading", foreground="#96d7ff", font=("Segoe UI", 13, "bold"),
                spacing1=8, spacing3=4,
            )
            guide_text.tag_configure(
                "code", foreground="#f5c778", font=("Consolas", 10),
                lmargin1=12, lmargin2=12,
            )
            in_code_block = False
            for line in guide.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("```"):
                    in_code_block = not in_code_block
                    continue
                if in_code_block:
                    guide_text.insert("end", line + "\n", "code")
                elif line.startswith("# "):
                    guide_text.insert("end", line[2:] + "\n", "heading")
                elif line.startswith("## "):
                    guide_text.insert("end", line[3:] + "\n", "subheading")
                elif line.startswith("### "):
                    guide_text.insert("end", line[4:] + "\n", "subheading")
                elif line.startswith("- "):
                    guide_text.insert("end", f"  • {line[2:]}\n")
                else:
                    guide_text.insert(
                        "end", line.replace("**", "").replace("`", "") + "\n"
                    )
            guide_text.configure(state="disabled")
        else:
            messagebox.showerror("Guide unavailable", "Futuree guide is not available in this folder.")

    def _load_example(self) -> None:
        example_path = Path(__file__).resolve().parent / "examples" / "triangle.futuree"
        if not example_path.exists():
            self._write_output("Example file not found.\n", clear=True)
            return
        self.file_path = example_path
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", example_path.read_text(encoding="utf-8"))
        self.root.title(f"{example_path.name} - Futuree IDE")
        self._write_output(f"Loaded example: {example_path}\n", clear=True)
        self._highlight_syntax()

    def _choose_example(self) -> None:
        examples_dir = Path(__file__).resolve().parent / "examples"
        example_path = filedialog.askopenfilename(
            title="Choose a Futuree example",
            initialdir=examples_dir,
            filetypes=[("Futuree examples", "*.futuree")],
        )
        if not example_path:
            return
        selected_path = Path(example_path)
        self.file_path = selected_path
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", selected_path.read_text(encoding="utf-8"))
        self.root.title(f"{selected_path.name} - Futuree IDE")
        self._write_output(f"Loaded example: {selected_path}\n", clear=True)
        self._highlight_syntax()


def main() -> int:
    root = tk.Tk()
    FutureeIDE(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
