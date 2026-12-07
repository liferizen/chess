бинарный парсер и редактор файлов minecraft nbt (level.dat, playerdata/*.dat) с нуля на struct + gzip.
читает все 12 типов тегов, дампит структуру в json и умеет менять поля по пути с сохранением типов.

посмотреть level.dat:
python nbt.py level.dat
поменять режим игры или время:
python nbt.py level.dat set Data.GameType 1 level_new.dat
python nbt.py level.dat set Data.DayTime 6000
