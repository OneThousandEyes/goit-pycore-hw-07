from collections import UserDict
from datetime import datetime, date, timedelta
import re


# ===================== МОДЕЛІ ДАНИХ =====================

class Field:
    def __init__(self, value):
        self.value = value

    def __str__(self):
        return str(self.value)


class Name(Field):
    def __init__(self, value: str):
        value = (value or "").strip()
        if not value:
            raise ValueError("Name cannot be empty")
        super().__init__(value)


class Phone(Field):
    '''10 цифр, зберігаємо тільки цифри.'''
    def __init__(self, value):
        digits = re.sub(r"\D", "", str(value))
        if len(digits) != 10:
            raise ValueError("Phone must contain exactly 10 digits")
        super().__init__(digits)


class Birthday(Field):
    '''Формат DD.MM.YYYY, зберігаємо date, не з майбутнього.'''
    def __init__(self, value):
        # Парсинг лише зі зрозумілим повідомленням про формат
        if isinstance(value, date):
            d = value
        elif isinstance(value, datetime):
            d = value.date()
        elif isinstance(value, str):
            try:
                d = datetime.strptime(value.strip(), "%d.%m.%Y").date()
            except ValueError:
                raise ValueError("Invalid date format. Use DD.MM.YYYY")
        else:
            raise ValueError("Invalid date format. Use DD.MM.YYYY")

        # Валідація «не з майбутнього»
        if d > date.today():
            raise ValueError("Birthday cannot be in the future")

        self.value = d

    def __str__(self):
        return self.value.strftime("%d.%m.%Y")


class Record:
    '''Одна картка контакту. Містить Name, список Phone, необов'язково Birthday.'''
    def __init__(self, name: str):
        self.name = Name(name)
        self.phones: list[Phone] = []
        self.birthday: Birthday | None = None

    def add_phone(self, phone: str):
        p = Phone(phone)
        if not any(existing.value == p.value for existing in self.phones):
            self.phones.append(p)

    def find_phone(self, phone: str):
        digits = re.sub(r"\D", "", str(phone))
        for p in self.phones:
            if p.value == digits:
                return p
        return None

    def remove_phone(self, phone: str) -> bool:
        target = self.find_phone(phone)
        if target:
            self.phones.remove(target)
            return True
        return False

    def edit_phone(self, phone_old: str, phone_new: str) -> bool:
        old_digits = re.sub(r"\D", "", str(phone_old))
        new_p = Phone(phone_new)
        for i, p in enumerate(self.phones):
            if p.value == old_digits:
                if any(x.value == new_p.value for x in self.phones):
                    self.phones.pop(i)
                    return True
                self.phones[i] = new_p
                return True
        return False

    def add_birthday(self, birthday: str | date | datetime):
        if self.birthday is not None:
            raise ValueError("Birthday is already set for this contact")
        self.birthday = Birthday(birthday)

    def __str__(self):
        phones_str = "; ".join(p.value for p in self.phones) if self.phones else "-"
        bday_str = str(self.birthday) if self.birthday else "-"
        return f"Contact name: {self.name.value}, phones: {phones_str}, birthday: {bday_str}"


class AddressBook(UserDict):
    '''Колекція записів контактів.'''
    def add_record(self, record: Record) -> None:
        self.data[record.name.value] = record

    def find(self, name: str):
        return self.data.get(name)

    def delete(self, name: str) -> bool:
        if name in self.data:
            del self.data[name]
            return True
        return False

    def get_upcoming_birthdays(self) -> list[dict]:
        """
        Повертає список словників:
        {"name": <ім'я>, "congratulation_date": "DD.MM.YYYY"}
        для ДН у найближчі 7 днів. Вітання з вихідних переносимо на понеділок.
        """
        today = date.today()
        result = []

        for record in self.data.values():
            if not record.birthday:
                continue
            bday: date = record.birthday.value

            candidate = date(today.year, bday.month, bday.day)
            if candidate < today:
                candidate = date(today.year + 1, bday.month, bday.day)

            delta_days = (candidate - today).days
            if 0 <= delta_days < 7:
                congrats = candidate
                if congrats.weekday() >= 5:  # 5=субота, 6=неділя
                    congrats += timedelta(days=(7 - congrats.weekday()))
                result.append({
                    "name": record.name.value,
                    "congratulation_date": congrats.strftime("%d.%m.%Y")
                })

        return sorted(
            result,
            key=lambda x: datetime.strptime(x["congratulation_date"], "%d.%m.%Y").date()
        )


# ===================== ДЕКОРАТОР ТА ХЕНДЛЕРИ =====================

def input_error(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except IndexError:
            return "Недостатньо аргументів для цієї команди."
        except KeyError as e:
            return f"Не знайдено: {e}"
        except ValueError as e:
            return str(e)
        except Exception as e:
            return f"Сталася помилка: {e}"
    return wrapper


@input_error
def add_contact(args, book: AddressBook):
    '''add [ім'я] [телефон]'''
    msg = need("add", args, 2)
    if msg:
        return msg
    name, phone, *_ = args
    record = book.find(name)
    message = "Contact updated."
    if record is None:
        record = Record(name)
        book.add_record(record)
        message = "Contact added."
    if phone:
        record.add_phone(phone)
    return message


@input_error
def change(args, book: AddressBook):
    '''change [ім'я] [старий] [новий]'''
    msg = need("change", args, 3)
    if msg: return msg
    name, old, new = args[0], args[1], args[2]
    rec = book.find(name)
    if rec is None:
        return "Контакт не знайдено."
    if rec.edit_phone(old, new):
        return "Номер змінено."
    return "Старий номер не знайдено."


@input_error
def phone(args, book: AddressBook):
    '''phone [ім'я]'''
    msg = need("phone", args, 1)
    if msg: return msg
    name = args[0]
    rec = book.find(name)
    if rec is None:
        return "Контакт не знайдено."
    if not rec.phones:
        return "У контакта немає телефонів."
    return ", ".join(p.value for p in rec.phones)


@input_error
def show_all(args, book: AddressBook):
    msg = need("all", args, 0)
    if msg: return msg
    if not book.data:
        return "Адресна книга порожня."
    lines = []
    for rec in book.data.values():
        lines.append(str(rec))
    return "\n".join(lines)


@input_error
def add_birthday(args, book: AddressBook):
    '''add-birthday [ім'я] [DD.MM.YYYY]'''
    msg = need("add-birthday", args, 2)
    if msg: return msg
    name, bday = args[0], args[1]
    rec = book.find(name)
    if rec is None:
        return "Контакт не знайдено. Спочатку додайте контакт командою: add [ім'я] [телефон]"
    rec.add_birthday(bday)
    return f"День народження для {name} додано."


@input_error
def show_birthday(args, book: AddressBook):
    '''show-birthday [ім'я]'''
    msg = need("show-birthday", args, 1)
    if msg: return msg
    name = args[0]
    rec = book.find(name)
    if rec is None:
        return "Контакт не знайдено."
    if not rec.birthday:
        return "День народження не встановлено."
    return str(rec.birthday)


@input_error
def birthdays(args, book: AddressBook):
    '''birthdays найближчим тижнем'''
    msg = need("birthdays", args, 0)
    if msg: return msg
    schedule = book.get_upcoming_birthdays()
    if not schedule:
        return "Найближчого тижня немає днів народження."
    # згрупуємо по даті
    by_date = {}
    for item in schedule:
        by_date.setdefault(item["congratulation_date"], []).append(item["name"])
    lines = []
    for d in sorted(by_date, key=lambda s: datetime.strptime(s, "%d.%m.%Y").date()):
        lines.append(f"{d}: {', '.join(by_date[d])}")
    return "\n".join(lines)


def hello(args, book):
    return "Вітаю! Чим можу допомогти?"


def exit_cmd(args, book):
    return "До зустрічі!"

# ===== ПІДКАЗКИ ДЛЯ КОМАНД =====
USAGE = {
    "add": "Використання: add <ім'я> <телефон>\nПриклад: add John 0931234567",
    "change": "Використання: change <ім'я> <старий_телефон> <новий_телефон>\nПриклад: change John 0931234567 0501112233",
    "phone": "Використання: phone <ім'я>\nПриклад: phone John",
    "all": "Використання: all",
    "add-birthday": "Використання: add-birthday <ім'я> <DD.MM.YYYY>\nПриклад: add-birthday John 15.08.1992",
    "show-birthday": "Використання: show-birthday <ім'я>\nПриклад: show-birthday John",
    "birthdays": "Використання: birthdays",
    "hello": "Використання: hello",
    "close": "Використання: close",
    "exit": "Використання: exit",
}

def need(cmd: str, args: list, n_required: int):
    '''Повертає текст підказки, якщо аргументів менше ніж потрібно.'''
    if len(args) < n_required:
        return "Недостатньо аргументів.\n" + USAGE.get(cmd, "Немає підказки для цієї команди.")
    return None

# ===================== ПАРСИНГ ТА ГОЛОВНИЙ ЦИКЛ =====================

COMMANDS = {
    "hello": hello,
    "add": add_contact,
    "change": change,
    "phone": phone,
    "all": show_all,
    "add-birthday": add_birthday,
    "show-birthday": show_birthday,
    "birthdays": birthdays,
    "close": exit_cmd,
    "exit": exit_cmd,
}

def parse_command(line: str):
    parts = line.strip().split()
    if not parts:
        return None, []
    cmd = parts[0].lower()
    args = parts[1:]
    return cmd, args


def main():
    book = AddressBook()
    print("Бот запущено. Введіть команду (hello, add, change, phone, all, add-birthday, show-birthday, birthdays, close/exit).")
    while True:
        line = input("> ")
        cmd, args = parse_command(line)
        if not cmd:
            continue
        handler = COMMANDS.get(cmd)
        if not handler:
            # невідома команда 
            print("Невідома команда.\nМожливі команди: " + ", ".join(COMMANDS.keys()))
            continue
        result = handler(args, book)
        print(result)
        if handler in (exit_cmd,):
            break


if __name__ == "__main__":
    main()
