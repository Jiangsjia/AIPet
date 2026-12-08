import sys
from PySide6.QtWidgets import QApplication
from ui.pet_window import PetWindow

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("MyAICat")
    app.setQuitOnLastWindowClosed(False)
    pet = PetWindow()
    pet.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
