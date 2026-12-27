from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout
from ui.side_pannel import SidePanel, NavigationButton
from ui.stack_panel import StackPanel


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Carmand Annual Leave Records")
        self.resize(1400,900)

        # Central Widget + Layout
        central_widget = QWidget()
        central_layout = QHBoxLayout()

        self.setCentralWidget(central_widget)
        central_widget.setLayout(central_layout)

        # Core Pannels - 4 Columns
        self.side_panel = SidePanel()
        self.stack_panel = StackPanel()

        for button in self.side_panel.buttons:
            button.page_requested.connect(
                self.stack_panel.change_page)

        central_layout.addWidget(self.side_panel,1)
        central_layout.addWidget(self.stack_panel,5)
        

        
    
    


       