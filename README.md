# Taize – baza kontaktów

Lokalna aplikacja do zarządzania kontaktami rodzin i gospodarstw przyjmujących pielgrzymów. Interfejs jest dostępny w przeglądarce, a dane są przechowywane w bazie SQLite na tym komputerze.

## Wymagania

- Python 3
- Brak dodatkowych zależności — aplikacja korzysta wyłącznie z biblioteki standardowej Pythona.

## Uruchomienie

W katalogu projektu uruchom:

```bash
python3 app.py
```

Aplikacja nasłuchuje lokalnie pod adresem <http://127.0.0.1:8765> i po chwili próbuje otworzyć go w domyślnej przeglądarce. Aby ją zamknąć, naciśnij `Ctrl+C` w terminalu.

## Dane i kopie zapasowe

Baza jest zapisywana w pliku `kontakty.db` w katalogu projektu. Przy uruchomieniu aplikacja tworzy kopię istniejącej bazy w katalogu `backups/`. Przycisk **Pobierz kopię bazy** pobiera aktualny plik SQLite.

W aplikacji można dodawać, edytować i usuwać wpisy, wyszukiwać i filtrować kontakty, oznaczać je jako sprawdzone oraz zapisywać notatki z rozmów telefonicznych. Dostępny jest także eksport do CSV z separatorem średnika, przeznaczony m.in. do otwarcia w arkuszu kalkulacyjnym.

Zawierająca dane baza i kopie zapasowe są lokalnymi plikami — przechowuj je i udostępniaj zgodnie z zasadami ochrony danych.

## Testy

Uruchom testy aplikacji poleceniem:

```bash
python3 -m unittest discover -s tests -v
```
