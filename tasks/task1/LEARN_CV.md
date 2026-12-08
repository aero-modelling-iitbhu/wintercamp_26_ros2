# Computer Vision: What You Need for Task 1

**Aeromodelling Club, IIT BHU: Drone Rescue Camp**

This sheet teaches every idea used in [Task 1](README.md). The examples use a small practice picture with **blue and
green** shapes. In the task you must work out for yourself how to find the survivors.

**How to use it:** type the examples yourself, run them, change a number and see what happens. The examples build on
each other, so keep adding them to one file, for example `learn.py`, and run it again after each part.

    source ~/wintercamp_26_ros2/env.sh
    cd ~
    mkdir -p cv_practice && cd cv_practice
    python3 learn.py

---

## 0. A little Python you need

| Idea | Example |
|---|---|
| list | `points = []` then `points.append((10, 20))` |
| tuple (a fixed pair) | `x, y = (10, 20)` |
| dictionary | `s = {"cell": "E4", "kind": "stable"}` then `s["cell"]` |
| loop | `for p in points: print(p)` |
| function | `def double(a): return 2 * a` |

---

## 1. An image is a table of numbers

An image is a grid of **pixels**. In Python it is a **NumPy array**. A colour image has three numbers per pixel.

Make your own practice picture:

```python
import cv2
import numpy as np

img = np.full((300, 400, 3), (90, 120, 140), dtype=np.uint8)     # brown "ground"
cv2.circle(img, (80, 80), 30, (200, 80, 20), -1)                 # blue circle
cv2.rectangle(img, (220, 60), (290, 120), (200, 80, 20), -1)     # blue square
cv2.circle(img, (150, 220), 35, (60, 180, 40), -1)               # green circle
cv2.circle(img, (320, 220), 4, (200, 80, 20), -1)                # a tiny blue speck
cv2.imwrite("shapes.png", img)

print(img.shape)        # (300, 400, 3): height, width, 3 numbers per pixel
print(img[80, 80])      # the pixel in the middle of the blue circle
```

Open `shapes.png` to look at it.

**Three things that confuse everyone:**

1. **OpenCV stores colours as Blue, Green, Red (BGR)**, not RGB.
2. To read a pixel you write **`img[y, x]`**: row first, then column.
3. Drawing functions take points as **`(x, y)`**.

The point `(0, 0)` is the **top left** corner. `x` grows to the right and `y` grows **downwards**.

To load and save pictures:

    photo = cv2.imread("some_picture.png")    # gives None if the path is wrong
    cv2.imwrite("copy.png", photo)

---

## 2. HSV: describing colour the way people do

In BGR, the same blue shirt in sunlight and in shadow has very different numbers. **HSV** separates the colour from
the brightness.

| Letter | Name | Meaning | Range in OpenCV |
|---|---|---|---|
| **H** | hue | which colour | 0 to 179 |
| **S** | saturation | how vivid: grey is low, pure colour is high | 0 to 255 |
| **V** | value | how bright: black is low | 0 to 255 |

Rough hue values:

| Colour | red | orange | yellow | green | cyan | blue | magenta | red again |
|---|---|---|---|---|---|---|---|---|
| H | 0 | 15 | 30 | 60 | 90 | 120 | 150 | 179 |

Hue is a **circle**: the two ends of the scale are the same colour.

Many other programs use a hue from 0 to 360. OpenCV uses half of that.

```python
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

print("blue  :", hsv[80, 80])
print("green :", hsv[220, 150])
print("ground:", hsv[10, 10])
```

Compare the three lines. Which numbers differ the most between the blue shape and the ground?

---

## 3. Thresholding: making a mask

A **mask** is a black and white image: **white (255)** where a pixel passes your test, **black (0)** where it does not.

`cv2.inRange(image, lower, upper)` makes a pixel white only if **all three** numbers are between `lower` and `upper`.

```python
lower = np.array([105, 120, 60])      # smallest H, S, V allowed
upper = np.array([130, 255, 255])     # largest H, S, V allowed
blue = cv2.inRange(hsv, lower, upper)
cv2.imwrite("mask_blue.png", blue)

print(blue.shape, np.unique(blue))            # one number per pixel: only 0 and 255
print("white pixels:", cv2.countNonZero(blue))
```

### How to choose the limits
1. Print the HSV values of several pixels **on** the object.
2. Print several pixels of things that must **not** be selected.
3. Find which of H, S or V separates the two groups.
4. Set the limits with some spare room, look at the mask, and change **one** number at a time.

| What you see in the mask | What it usually means |
|---|---|
| the object is missing | your limits are too tight |
| background is white too | your limits are too loose |
| the object has holes | part of it is outside the limits (shadow or shine) |

### Combining masks
Sometimes you need two ranges. `cv2.bitwise_or` gives white where **either** mask is white.

```python
green = cv2.inRange(hsv, np.array([45, 120, 60]), np.array([75, 255, 255]))
blue_or_green = cv2.bitwise_or(blue, green)
cv2.imwrite("mask_both.png", blue_or_green)
```

**Think:** when would a *single* colour need two ranges? Look at the hue table again.

---

## 4. Cleaning a mask

Real masks have small white dots and small black holes. **Morphological operations** fix them. They slide a small
shape, the **kernel**, over the mask.

| Operation | What it does | Use it to |
|---|---|---|
| erosion | shrinks white areas | |
| dilation | grows white areas | |
| **opening** = erosion, then dilation | removes small white dots | remove noise |
| **closing** = dilation, then erosion | fills small black holes | repair objects |

```python
kernel = np.ones((11, 11), np.uint8)
opened = cv2.morphologyEx(blue, cv2.MORPH_OPEN, kernel)       # the tiny speck disappears
closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)
cv2.imwrite("mask_clean.png", closed)

print("before:", cv2.countNonZero(blue), " after:", cv2.countNonZero(closed))
```

**Try:** kernel sizes 3, 5 and 51. What happens to the real shapes when the kernel is too big?

---

## 5. Contours: finding each object

A **contour** is the outline of one white patch.

```python
contours, _ = cv2.findContours(blue, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
print("patches found:", len(contours))

for c in contours:
    print("area:", cv2.contourArea(c))
```

- `cv2.RETR_EXTERNAL` keeps only the **outer** outlines.
- There are three patches here, because the tiny speck counts too. **Area** tells real objects from noise.

### Where is the centre?
**Way 1: the bounding box**, the smallest upright rectangle around the patch:

```python
for c in contours:
    x, y, w, h = cv2.boundingRect(c)
    print("box centre:", (x + w // 2, y + h // 2))
```

**Way 2: moments**, which give the "centre of mass" of the shape:

```python
for c in contours:
    m = cv2.moments(c)
    if m["m00"] > 0:                      # never divide by zero
        cx = int(m["m10"] / m["m00"])
        cy = int(m["m01"] / m["m00"])
        print("moment centre:", (cx, cy))
```

**Think:** for which shapes would the two ways give different answers?

### Draw what you found
Drawing on a copy of the picture is the best way to check your work.

```python
result = img.copy()
cv2.drawContours(result, contours, -1, (0, 0, 255), 2)
for c in contours:
    x, y, w, h = cv2.boundingRect(c)
    cv2.rectangle(result, (x, y), (x + w, y + h), (255, 255, 255), 1)
cv2.imwrite("found.png", result)
```

---

## 6. From pixels to a map position

Suppose a picture is divided into squares of 100 pixels. Integer division, `//`, tells you which square a point is in:

```python
x, y = 255, 90
column = x // 100          # 2  (the third column, counting from 0)
row = y // 100             # 0  (the first row)
print("ABCD"[column] + str(row + 1))       # C1
```

The Task 1 photo also has a white margin around the grid, so there is a helper that does this for you:
`pixel_to_cell(x, y)`. It returns something like `"E4"`, or `None` for a point outside the grid.

---

## 7. The whole pipeline

    picture -> HSV -> mask -> clean -> contours -> remove small ones -> centres -> map position

When the answer is wrong, **check the stages from the left**. Save a picture after each one and find the first stage
that looks wrong.

---

## 8. When the picture gets worse

| Problem | What it does to colours |
|---|---|
| shadow | mostly lowers V |
| haze or dust | makes colours paler and mixes them with grey |
| noise | small random changes, which create dots in masks |

To write vision code that survives this:
- do not choose limits from a single pixel in a single picture,
- test on several pictures, including the worst one,
- leave some room in your limits, but not so much that the background gets in,
- let the minimum area remove what slips through.

---

## 9. Common errors

| Message or symptom | Likely cause |
|---|---|
| `error: (-215:Assertion failed) !_src.empty()` | `cv2.imread` returned `None`: wrong path or folder |
| the colours look swapped | you treated BGR as RGB |
| reading a pixel gives the wrong spot, or `IndexError` | you wrote `img[x, y]` instead of `img[y, x]` |
| the mask is completely black | limits too tight, or you used the BGR image instead of the HSV one |
| `ZeroDivisionError` | a patch with `m00 = 0`: check before dividing |
| far too many patches | clean the mask, or raise the minimum area |

---

## 10. Practise before the task
1. Add a red circle to the practice picture and make a mask of it.
2. Count only the **circles and squares larger than 500 pixels**, whatever their colour.
3. Darken the whole picture with `dark = (img * 0.5).astype(np.uint8)`. Do your masks still work? Which HSV number
   changed?
4. Print the centre of every blue shape and check it against the coordinates used to draw it.
5. Open `practice/seed_11.png` from Task 1 and print the HSV values at a few places.

## Check yourself
- What are H, S and V?
- What is a mask, and what do its two values mean?
- What is the difference between opening and closing?
- Why do we check the area of a contour?

## Watch
Short videos on the same ideas (the examples may use other colours and pictures):
- [How to choose HSV Color Range for Masking](https://www.youtube.com/watch?v=m5WkLhjLqLo): picking the limits (section 3)
- [Detecting & Filtering Colors, OpenCV with Python (HSV)](https://www.youtube.com/watch?v=UrOUgEnFawk): HSV and `inRange`
- [Retrieving the center and contour of an object with OpenCV](https://www.youtube.com/watch?v=bwhAtgSVTzU): contours and centres (section 5)

Remember: red sits at **both ends** of the hue scale, so it may need two ranges.

## Read more
- OpenCV Python tutorials, on the OpenCV documentation site: *Changing Colorspaces*, *Image Thresholding*,
  *Morphological Transformations*, *Contours*
- [The official Python tutorial](https://docs.python.org/3/tutorial/)

Now go to [Task 1](README.md).
