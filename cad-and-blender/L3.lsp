(defun _lastent ()
  (entlast)
)

(defun _box (x y z lx ly lz /)
  (command "_.BOX" (list x y z) "_L" lx ly lz)
  (entlast)
)

(defun _cyl-z (x y z r h /)
  (command "_.CYLINDER" (list x y z) r h)
  (entlast)
)

(defun _rot3d (ent p1 p2 ang)
  (command "_.ROTATE3D" ent "" p1 p2 (* 180.0 (/ ang pi)))
  ent
)

(defun _union (a b)
  (command "_.UNION" a b "")
  a
)

(defun _sub (a b)
  (command "_.SUBTRACT" a "" b "")
  a
)

(defun _mkSlope (x0 xW yNear zBot yFar zTop / dy dz ang blk cut res)

  ; Геометрия скоса
  (setq dy (- yFar yNear))
  (setq dz (- zTop zBot))
  (setq ang (atan (/ dz dy)))


  ; Основной блок
  (setq blk
    (_box
      x0
      yNear
      zBot
      xW
      dy
      dz
    )
  )

  ; Режущий блок
  (setq cut
    (_box
      (- x0 50.0)
      (- yNear 200.0)
      zTop
      (+ xW 100.0)
      400.0
      400.0
    )
  )

  ; Поворот режущего тела
  (_rot3d
    cut
    (list x0 yFar zTop)
    (list (+ x0 1.0) yFar zTop)
    ang
  )

  ; Вычитание
  (setq res (_sub blk cut))
  res
)

(defun c:BOX_CYL_CUT
(
  / result
    box cyl
    topBox topCyl
    sideL sideR
    baseL baseR
    slopeL slopeR
)

  (setvar "CMDECHO" 0)

  ; Нижний бокс 100x60x10

  (setq box
    (_box 0.0 0.0 0.0 100.0 60.0 10.0)
  )

  ; Цилиндрический вырез

  ; Центр:
  ; X=50
  ; Y=0
  ; Z=0
  ;
  ; Высота 10 вдоль Z

  (setq cyl
    (_cyl-z 50.0 0.0 0.0 10.0 10.0)
  )

  (setq result (_sub box cyl))

  ; Верхний бокс 60x30x50

  (setq topBox
    (_box 20.0 30.0 10.0 60.0 30.0 50.0)
  )

  (setq result (_union result topBox))


  ; Верхний цилиндр 

  ; Для команды CYLINDER:
  ; стартовая точка = нижнее основание

  (setq topCyl
    (_cyl-z 50.0 30.0 60.0 10.0 60.0)
  )

  (_rot3d
    topCyl
    '(50.0 30.0 60.0)
    '(51.0 30.0 60.0)
    (- (/ pi 2.0))
  )

  (setq result (_sub result topCyl))

  ; Верхние боковые стойки

  (setq sideL
    (_box 0.0 50.0 10.0 20.0 10.0 50.0)
  )

  (setq sideR
    (_box 80.0 50.0 10.0 20.0 10.0 50.0)
  )

  (setq result (_union result sideL))
  (setq result (_union result sideR))

  ; Нижние боковые основания

  (setq baseL
    (_box 0.0 10.0 0.0 10.0 50.0 30.0)
  )

  (setq baseR
    (_box 90.0 10.0 0.0 10.0 50.0 30.0)
  )

  (setq result (_union result baseL))
  (setq result (_union result baseR))

  ; Скосы

  (setq slopeL
    (_mkSlope
      0.0
      10.0
      10.0
      30.0
      50.0
      60.0
    )
  )

  (setq slopeR
    (_mkSlope
      90.0
      10.0
      10.0
      30.0
      50.0
      60.0
    )
  )

  (setq result (_union result slopeL))
  (setq result (_union result slopeR))

  (setvar "CMDECHO" 1)

  (princ "\nBOX_CYL_CUT: готово.")
  (princ)
)

(princ "\nЗагружено: box_cyl_cut_pure.lsp")
(princ "\nКоманда: BOX_CYL_CUT")
(princ)