;;; ЛР4, вариант 4. Правильный пятиугольник.
;;; Строит призму, секущую плоскость и полигон сечения.
;;; Запуск в AutoCAD: APPLOAD -> LR4_VAR4_PENTAGON_SECTION.lsp -> команда LR4VAR4

(defun c:LR4VAR4 (/ cx cy z0 r h ang xi t p1 p2 p3 p4 p5 base reg prism plane secpts)
  (setq cx 10.000000)
  (setq cy 45.000000)
  (setq z0 20.000000)
  (setq r 20.000000)
  (setq h 65.000000)
  (setq ang 40.000000)
  (setq xi 40.000000)
  (setq t (tan (* pi (/ ang 180.0))))
  (defun zp (x) (* -1.0 t (- x xi)))

  (command "_.ERASE" "_ALL" "")
  (command "_.UCS" "_W")

  ;; Вершины правильного пятиугольника основания.
  (setq p1 (list 10.000000 65.000000 0.0))
  (setq p2 (list -9.021130 51.180340 0.0))
  (setq p3 (list -1.755705 28.819660 0.0))
  (setq p4 (list 21.755705 28.819660 0.0))
  (setq p5 (list 29.021130 51.180340 0.0))

  ;; Основание -> REGION -> EXTRUDE.
  (command "_.PLINE" p1 p2 p3 p4 p5 "_C")
  (setq base (entlast))
  (command "_.REGION" base "")
  (setq reg (entlast))
  (command "_.EXTRUDE" reg "" h)
  (setq prism (entlast))
  (command "_.MOVE" prism "" '(0 0 0) (list 0 0 z0))

  ;; Секущая плоскость: след пересекает ось X при X=40, угол 40 градусов.
  (command "_.COLOR" 1)
  (setq p1 (list -15 20 (zp -15)))
  (setq p2 (list 35 20 (zp 35)))
  (setq p3 (list 35 75 (zp 35)))
  (setq p4 (list -15 75 (zp -15)))
  (command "_.3DFACE" p1 p2 p3 p4 "")
  (setq plane (entlast))

  ;; Полигон сечения, построенный по пересечению плоскости с призмой.
  (command "_.COLOR" 2)
  (command "_.3DPOLY"
    (list 16.164928 28.819660 20.000000)
    (list 16.164928 60.520918 20.000000)
    (list 10.000000 65.000000 25.172989)
    (list -9.021130 51.180340 41.133612)
    (list -1.755705 28.819660 35.037197)
    "_C")

  (command "_.COLOR" "BYLAYER")
  (command "_.VPOINT" (list -1 -1 1))
  (command "_.ZOOM" "_E")
  (princ "\nЛР4 вариант 4 построена: призма + секущая плоскость + контур сечения.")
  (princ)
)
