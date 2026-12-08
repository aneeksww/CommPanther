# This is a sample Python script.

# Press Shift+F10 to execute it or replace it with your code.
# Press Double Shift to search everywhere for classes, files, tool windows, actions, and settings.


def print_hi(name):
    # Use a breakpoint in the code line below to debug your script.
    print(f'Hi, {name}')  # Press Ctrl+F8 to toggle the breakpoint.


# Press the green button in the gutter to run the script.
if __name__ == '__main__':
    print_hi('PyCharm')

# See PyCharm help at https://www.jetbrains.com/help/pycharm/

from sqlalchemy import text
from src.commpanther.storage.database import engine

try:
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database();")
        )

        print("Подключение успешно!")
        print("База данных:", result.scalar())

except Exception as error:
    print("Ошибка подключения:", error)