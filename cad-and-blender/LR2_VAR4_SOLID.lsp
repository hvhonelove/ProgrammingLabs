(defun c:LR2VAR4 ( / base c1 c2 cyl1 cyl2 upper groove w1 w2 )
  (command "_.UCS" "_W")
  (setvar "CMDECHO" 0)

  ;; Основание 100x60x20
  (command "_.BOX" '(0 0 0) "_L" 100 60 20)
  (setq base (entlast))

  ;; Левый вырез в основании
  (command "_.CYLINDER" '(0 30 0) 10 20)
  (setq cyl1 (entlast))
  (command "_.SUBTRACT" base "" cyl1 "")
  (setq base (entlast))

  ;; Правый вырез в основании
  (command "_.CYLINDER" '(100 30 0) 10 20)
  (setq cyl2 (entlast))
  (command "_.SUBTRACT" base "" cyl2 "")
  (setq base (entlast))

  ;; Центральная надстройка 40x20x60
  (command "_.BOX" '(30 20 20) "_L" 40 20 60)
  (setq upper (entlast))

  ;; Верхний цилиндрический паз
  (command "_.CYLINDER" '(50 20 80) 10 "_C" '(50 40 80))
  (setq groove (entlast))
  (command "_.SUBTRACT" upper "" groove "")
  (setq upper (entlast))

  ;; Левый клин 20x10x60
  (command "_.WEDGE" '(10 25 20) "_L" 20 10 60)
  (setq w1 (entlast))

  ;; Правый клин
  (command "_.WEDGE" '(70 25 20) "_L" 20 10 60)
  (setq w2 (entlast))
  (command "_.ROTATE3D" w2 "" "_2" '(70 25 20) '(70 35 20) 180)

  ;; Объединение
  (command "_.UNION" base upper w1 w2 "")
  (command "_.VPOINT" '(-1 -1 1))
  (princ "\nМодель построена. Для красивого вида выполните HIDE или RENDER.")
  (setvar "CMDECHO" 1)
  (princ)
)
