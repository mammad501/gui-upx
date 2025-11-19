import sys
import os
import subprocess
import re
import shutil
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QFileDialog,
    QComboBox, QHBoxLayout, QMessageBox, QListWidget, QListWidgetItem,
    QProgressBar, QTabWidget, QCheckBox, QScrollArea, QGroupBox, QFrame,
    QTextEdit
)
from PySide6.QtGui import QFont, QIcon, QDragEnterEvent, QDropEvent
from PySide6.QtCore import Qt, QThread, Signal
import qt_material

# -------------------------------
# Themes
# -------------------------------
THEMES = {
    "Dark Amber": "dark_amber.xml",
    "Dark Blue": "dark_blue.xml",
    "Dark Cyan": "dark_cyan.xml",
    "Dark LightGreen": "dark_lightgreen.xml",
    "Dark Pink": "dark_pink.xml",
    "Dark Purple": "dark_purple.xml",
    "Dark Red": "dark_red.xml",
    "Dark Teal": "dark_teal.xml",
    "Dark Yellow": "dark_yellow.xml"
}

# -------------------------------
# Thread for executing UPX on each file and returning output
# -------------------------------
class UPXThread(QThread):
    progress = Signal(int)
    finished = Signal(str, bool, int, str)

    def __init__(self, file_path, options):
        super().__init__()
        self.file_path = file_path
        self.options = options

    def run(self):
        try:
            # Check UPX in PATH
            upx_exe = shutil.which("upx")
            if not upx_exe:
                # fallback to upx.exe inside project folder
                upx_exe = os.path.join(os.getcwd(), "upx.exe")
                if not os.path.exists(upx_exe):
                    self.finished.emit(self.file_path, False, os.path.getsize(self.file_path),
                                       "UPX not found in PATH or project folder!")
                    return

            cmd = [upx_exe] + self.options + [self.file_path]
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            output = ""
            for line in process.stdout:
                output += line
                match = re.search(r'(\d+)%', line)
                if match:
                    self.progress.emit(int(match.group(1)))
            process.wait()
            success = process.returncode == 0
            final_size = os.path.getsize(self.file_path)
            self.finished.emit(self.file_path, success, final_size, output)
        except Exception as e:
            self.finished.emit(self.file_path, False, os.path.getsize(self.file_path), str(e))

# -------------------------------
# Main GUI class
# -------------------------------
class UltimateUPXGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("mammad501 UPX GUI")
        self.setGeometry(100, 50, 1100, 750)
        self.setAcceptDrops(True)
        self.file_list = []
        self.threads = []
        self.progress_bars = {}
        self.initUI()

    # -------------------------------
    # User Interface setup
    # -------------------------------
    def initUI(self):
        main_layout = QVBoxLayout()

        # Title label
        title = QLabel("mammad501 UPX GUI")
        title.setFont(QFont("Segoe UI", 28, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title)

        # Tab widget
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # ---------- Main Tab ----------
        self.main_tab = QWidget()
        self.tabs.addTab(self.main_tab, "Main")
        main_layout_tab = QVBoxLayout(self.main_tab)

        # File list
        self.list_widget = QListWidget()
        main_layout_tab.addWidget(self.list_widget)

        # Buttons layout
        btn_layout = QHBoxLayout()
        select_btn = QPushButton("Select Files")
        select_btn.setIcon(QIcon.fromTheme("document-open"))
        select_btn.clicked.connect(self.select_files)
        btn_layout.addWidget(select_btn)

        compress_btn = QPushButton("Compress")
        compress_btn.setIcon(QIcon.fromTheme("package"))
        compress_btn.clicked.connect(lambda: self.run_upx('compress'))
        btn_layout.addWidget(compress_btn)

        decompress_btn = QPushButton("Decompress")
        decompress_btn.setIcon(QIcon.fromTheme("edit-undo"))
        decompress_btn.clicked.connect(lambda: self.run_upx('decompress'))
        btn_layout.addWidget(decompress_btn)

        test_btn = QPushButton("Test")
        test_btn.setIcon(QIcon.fromTheme("system-run"))
        test_btn.clicked.connect(lambda: self.run_upx('test'))
        btn_layout.addWidget(test_btn)

        list_btn = QPushButton("List")
        list_btn.setIcon(QIcon.fromTheme("view-list"))
        list_btn.clicked.connect(lambda: self.run_upx('list'))
        btn_layout.addWidget(list_btn)

        remove_btn = QPushButton("Remove Selected")
        remove_btn.setIcon(QIcon.fromTheme("edit-delete"))
        remove_btn.clicked.connect(self.remove_selected)
        btn_layout.addWidget(remove_btn)

        main_layout_tab.addLayout(btn_layout)

        # Compression Level
        level_layout = QHBoxLayout()
        level_layout.addWidget(QLabel("Compression Level:"))
        self.level_combo = QComboBox()
        self.level_combo.addItems(["-1 (fast)", "-2", "-3", "-4", "-5", "-6", "-7", "-8", "-9", "--best", "--ultra-brute"])
        level_layout.addWidget(self.level_combo)
        main_layout_tab.addLayout(level_layout)

        # UPX output
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        main_layout_tab.addWidget(self.output_text)

        # ---------- Advanced Tab ----------
        self.advanced_tab = QWidget()
        self.tabs.addTab(self.advanced_tab, "Advanced")
        adv_layout = QVBoxLayout(self.advanced_tab)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        adv_layout.addWidget(scroll)
        adv_content = QFrame()
        scroll.setWidget(adv_content)
        adv_form = QVBoxLayout(adv_content)

        # Overlay Options
        overlay_group = QGroupBox("Overlay Options")
        overlay_layout = QVBoxLayout()
        self.chk_overlay_copy = QCheckBox("Copy Overlay (--overlay=copy)")
        self.chk_overlay_strip = QCheckBox("Strip Overlay (--overlay=strip)")
        self.chk_overlay_skip = QCheckBox("Skip Overlay (--overlay=skip)")
        overlay_layout.addWidget(self.chk_overlay_copy)
        overlay_layout.addWidget(self.chk_overlay_strip)
        overlay_layout.addWidget(self.chk_overlay_skip)
        overlay_group.setLayout(overlay_layout)
        adv_form.addWidget(overlay_group)

        # File System Options
        fs_group = QGroupBox("File System Options")
        fs_layout = QVBoxLayout()
        self.chk_force_overwrite = QCheckBox("Force Overwrite (--force-overwrite)")
        self.chk_no_mode = QCheckBox("Do not preserve mode (--no-mode)")
        self.chk_no_owner = QCheckBox("Do not preserve owner (--no-owner)")
        self.chk_no_time = QCheckBox("Do not preserve file timestamp (--no-time)")
        fs_layout.addWidget(self.chk_force_overwrite)
        fs_layout.addWidget(self.chk_no_mode)
        fs_layout.addWidget(self.chk_no_owner)
        fs_layout.addWidget(self.chk_no_time)
        fs_group.setLayout(fs_layout)
        adv_form.addWidget(fs_group)

        # Backup Options
        backup_group = QGroupBox("Backup Options")
        backup_layout = QVBoxLayout()
        self.chk_backup = QCheckBox("Keep backup files (-k / --backup)")
        self.chk_no_backup = QCheckBox("No backup (--no-backup)")
        backup_layout.addWidget(self.chk_backup)
        backup_layout.addWidget(self.chk_no_backup)
        backup_group.setLayout(backup_layout)
        adv_form.addWidget(backup_group)

        # Misc Options
        misc_group = QGroupBox("Misc Options")
        misc_layout = QVBoxLayout()
        self.chk_no_color = QCheckBox("No Color (--no-color)")
        self.chk_color = QCheckBox("Color (--color)")
        self.chk_mono = QCheckBox("Mono (--mono)")
        self.chk_no_progress = QCheckBox("No Progress (--no-progress)")
        self.chk_force = QCheckBox("Force compression (-f)")  
        for chk in [self.chk_no_color, self.chk_color, self.chk_mono, self.chk_no_progress, self.chk_force]:
            misc_layout.addWidget(chk)
        misc_group.setLayout(misc_layout)
        adv_form.addWidget(misc_group)

        # Platform Options
        platform_group = QGroupBox("Platform Specific Options")
        platform_layout = QVBoxLayout()
        self.chk_win32_exports = QCheckBox("Compress Exports (--compress-exports=1)")
        self.chk_win32_icons = QCheckBox("Compress Icons (--compress-icons=1)")
        self.chk_win32_resources = QCheckBox("Compress Resources (--compress-resources=1)")
        self.chk_strip_relocs = QCheckBox("Strip Relocations (--strip-relocs=1)")
        self.chk_linux_build_id = QCheckBox("Preserve Build ID (--preserve-build-id)")
        self.chk_ps1_8bit = QCheckBox("8-bit Compression (--8-bit)")
        self.chk_ps1_8mib = QCheckBox("8MiB RAM Limit (--8mib-ram)")
        self.chk_ps1_boot_only = QCheckBox("Boot Only (--boot-only)")
        self.chk_ps1_no_align = QCheckBox("No Align (--no-align)")
        self.chk_dos_8086 = QCheckBox("8086 Compatibility (--8086)")
        self.chk_dos_no_reloc = QCheckBox("No Reloc (--no-reloc)")
        self.chk_watcom_le = QCheckBox("LE Output (--le)")
        self.chk_djgpp_coff = QCheckBox("COFF Output (--coff)")
        for chk in [self.chk_win32_exports, self.chk_win32_icons, self.chk_win32_resources,
                    self.chk_strip_relocs, self.chk_linux_build_id,
                    self.chk_ps1_8bit, self.chk_ps1_8mib, self.chk_ps1_boot_only, self.chk_ps1_no_align,
                    self.chk_dos_8086, self.chk_dos_no_reloc, self.chk_watcom_le, self.chk_djgpp_coff]:
            platform_layout.addWidget(chk)
        platform_group.setLayout(platform_layout)
        adv_form.addWidget(platform_group)

        # Theme selection
        theme_layout = QHBoxLayout()
        theme_layout.addWidget(QLabel("Choose Theme:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(THEMES.keys()))
        self.theme_combo.currentTextChanged.connect(self.change_theme)
        theme_layout.addWidget(self.theme_combo)
        main_layout.addLayout(theme_layout)

        # Footer with GitHub link
        footer_layout = QHBoxLayout()
        footer_layout.addStretch()
        github_label = QLabel('<a href="https://github.com/mammad501">GitHub: mammad501</a>')
        github_label.setOpenExternalLinks(True)
        github_label.setAlignment(Qt.AlignRight)
        footer_layout.addWidget(github_label)
        main_layout.addLayout(footer_layout)

        self.setLayout(main_layout)

        # Default theme
        qt_material.apply_stylesheet(app, theme=THEMES["Dark Teal"])

    # -------------------------------
    # Drag & Drop events
    # -------------------------------
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        for url in urls:
            file_path = url.toLocalFile()
            if os.path.isfile(file_path) and file_path not in self.file_list:
                self.file_list.append(file_path)
                self.add_file_item(file_path)

    # -------------------------------
    # Add file to the list
    # -------------------------------
    def add_file_item(self, file_path):
        size = os.path.getsize(file_path)
        file_name = os.path.basename(file_path)
        
        item_widget = QWidget()
        layout = QHBoxLayout()
        layout.setContentsMargins(5, 2, 5, 2)
        label = QLabel(f"{file_name} | Size: {size/1024:.2f} KB")
        progress_bar = QProgressBar()
        progress_bar.setValue(0)
        layout.addWidget(label)
        layout.addWidget(progress_bar)
        item_widget.setLayout(layout)
        
        item = QListWidgetItem()
        item.setSizeHint(item_widget.sizeHint())
        self.list_widget.addItem(item)
        self.list_widget.setItemWidget(item, item_widget)
        self.progress_bars[file_path] = progress_bar

    # -------------------------------
    # Select files via dialog
    # -------------------------------
    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select Executables", "", "Executable Files (*.exe)")
        for file_path in files:
            if file_path not in self.file_list:
                self.file_list.append(file_path)
                self.add_file_item(file_path)

    # -------------------------------
    # Remove selected files from list
    # -------------------------------
    def remove_selected(self):
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "Info", "No files selected to remove!")
            return
        for item in selected_items:
            row = self.list_widget.row(item)
            file_widget = self.list_widget.itemWidget(item)
            label = file_widget.layout().itemAt(0).widget()
            file_path = self.file_list[row]
            if file_path in self.progress_bars:
                del self.progress_bars[file_path]
            if file_path in self.file_list:
                self.file_list.remove(file_path)
            self.list_widget.takeItem(row)

    # -------------------------------
    # Build UPX arguments
    # -------------------------------
    def build_options(self, operation):
        options = []
        level = self.level_combo.currentText().split()[0]
        if operation == 'compress':
            options.append(level)
        elif operation == 'decompress':
            options.append('-d')
        elif operation == 'test':
            options.append('-t')
        elif operation == 'list':
            options.append('-l')

        # Advanced options
        for chk, arg in [
            (self.chk_overlay_copy, '--overlay=copy'),
            (self.chk_overlay_strip, '--overlay=strip'),
            (self.chk_overlay_skip, '--overlay=skip'),
            (self.chk_force_overwrite, '--force-overwrite'),
            (self.chk_no_mode, '--no-mode'),
            (self.chk_no_owner, '--no-owner'),
            (self.chk_no_time, '--no-time'),
            (self.chk_backup, '-k'),
            (self.chk_no_backup, '--no-backup'),
            (self.chk_no_color, '--no-color'),
            (self.chk_color, '--color'),
            (self.chk_mono, '--mono'),
            (self.chk_no_progress, '--no-progress'),
            (self.chk_force, '-f'),  
            (self.chk_win32_exports, '--compress-exports=1'),
            (self.chk_win32_icons, '--compress-icons=1'),
            (self.chk_win32_resources, '--compress-resources=1'),
            (self.chk_strip_relocs, '--strip-relocs=1'),
            (self.chk_linux_build_id, '--preserve-build-id'),
            (self.chk_ps1_8bit, '--8-bit'),
            (self.chk_ps1_8mib, '--8mib-ram'),
            (self.chk_ps1_boot_only, '--boot-only'),
            (self.chk_ps1_no_align, '--no-align'),
            (self.chk_dos_8086, '--8086'),
            (self.chk_dos_no_reloc, '--no-reloc'),
            (self.chk_watcom_le, '--le'),
            (self.chk_djgpp_coff, '--coff')
        ]:
            if chk.isChecked():
                options.append(arg)

        return options

    # -------------------------------
    # Run UPX on files
    # -------------------------------
    def run_upx(self, operation):
        if not self.file_list:
            QMessageBox.warning(self, "Warning", "Please select files first!")
            return
        self.threads = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            file_widget = self.list_widget.itemWidget(item)
            label = file_widget.layout().itemAt(0).widget()
            progress_bar = file_widget.layout().itemAt(1).widget()
            file_path = self.file_list[i]
            options = self.build_options(operation)
            thread = UPXThread(file_path, options)
            thread.progress.connect(progress_bar.setValue)
            thread.finished.connect(lambda fp, s, f, out, pb=progress_bar, lbl=label: self.on_finished(fp, s, f, out, pb, lbl))
            self.threads.append(thread)
            thread.start()

    # -------------------------------
    # Display output when finished
    # -------------------------------
    def on_finished(self, file_path, success, final_size, output, progress_bar, label):
        label.setText(f"{os.path.basename(file_path)} | Size: {final_size/1024:.2f} KB | {'✅' if success else '❌'}")
        progress_bar.setValue(100 if success else 0)
        progress_bar.setStyleSheet(f"QProgressBar::chunk {{background-color: {'#00FF6A' if success else '#FF3B3B'};}}")
        self.output_text.append(f"Output for {os.path.basename(file_path)}:\n{output}\n{'-'*60}\n")

    # -------------------------------
    # Change theme
    # -------------------------------
    def change_theme(self, theme_name):
        xml = THEMES.get(theme_name, "dark_teal.xml")
        qt_material.apply_stylesheet(app, theme=xml)

# -------------------------------
# Main execution
# -------------------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = UltimateUPXGUI()
    window.show()
    sys.exit(app.exec())
