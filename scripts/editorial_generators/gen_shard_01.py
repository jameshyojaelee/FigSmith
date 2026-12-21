"""Clinical editorial plates. Each row pairs a device or setting with five specific subjects."""

import re
import svg_kit as kit

# Drawing notation: rounded box, circle, ellipse or absolute path.
# Numeric suffixes select tint, base, shade, lumen or open contour.
ART = """
brain e0 20 20 17 18;p4 M20 4V36M9 10Q18 10 15 17M4 21Q12 18 13 24M10 32Q9 27 15 27M29 8Q22 12 26 16M36 21Q28 17 26 24M30 32Q30 27 25 27;p1 M13 16L20 20L27 16L23 24H17Z
heart p1 M20 36C-3 23 1 2 14 7L20 12Q32 0 37 15Q39 25 20 36Z;p4 M6 20H14L17 15L21 26L24 20H34;r0 16 2 6 8 2
lung p0 M15 9Q3 11 2 32Q3 38 16 32Z;p0 M25 9Q37 11 38 32Q37 38 24 32Z;p4 M20 2V15L9 24M20 15L31 24M13 21V28M27 21V28;r1 18 3 4 11 1
kidney p1 M17 17C25 -1 1 0 2 19Q6 39 16 24L12 19Z;p1 M23 17C15 -1 39 0 38 19Q34 39 24 24L28 19Z;p4 M12 19Q20 17 17 37M28 19Q20 17 23 37
bone p0 M9 29C-4 27 3 16 10 21L21 10C15 1 31 0 30 9C41 7 39 23 30 18L18 30C23 39 8 41 9 29Z;p4 M12 24L24 12M17 27L27 17;c1 10 27 2
eye p3 M1 20Q20 -4 39 20Q20 44 1 20Z;c1 20 20 10;c2 20 20 5;p4 M7 11Q20 1 33 11
liver p1 M2 30Q0 5 16 7L38 10Q36 23 23 22Q4 38 2 30Z;p4 M21 8L23 22M8 17L17 19L21 13;e0 18 27 4 7
fetus e0 20 20 17 19;c1 16 13 7;p1 M13 20Q3 31 21 34Q34 32 29 20L23 28L18 20Z;p4 M18 22L27 17M23 28L18 25
vessel p0 M2 13H16L30 2L36 9L25 18L39 24L35 33L18 24H2Z;p4 M4 18H18L32 6M18 18L35 28;e1 12 19 5 3
thyroid p1 M18 17C-1 -15 -4 47 13 34L20 24L27 34C44 47 41 -15 22 17Z;r0 17 2 6 13 2;p4 M17 7H23M17 11H23M18 28H22M18 33H22
lesion e0 20 20 18 15;c1 25 16 8;c2 23 14 3;p4 M3 23Q15 16 19 34M10 28L13 22
breast p0 M6 3Q7 14 33 18Q40 34 6 36Z;p4 M10 15L30 23L11 29M13 22L30 23;c2 18 26 4;c1 36 23 2
spine r0 14 2 12 36 5;r1 8 4 23 8 2;r1 9 16 23 8 2;r1 8 28 23 8 2;p4 M3 8H8M4 20H9M3 32H8
joint p0 M8 2L13 10Q5 22 26 17Q31 11 22 9L19 2Z;p1 M17 38L15 30Q7 22 25 21Q36 24 25 31L27 38Z;p4 M5 15Q1 20 6 25M30 12Q38 18 33 25
skin r0 2 12 36 24 3;p1 M2 13Q9 8 17 13Q30 18 38 12V20H2Z;p4 M9 26H17M23 30H32M10 32H13;p2 M15 4Q22 7 22 26L19 26Z
colon p0 M16 37V29H8Q2 29 3 21V9Q3 2 10 3H31Q38 3 37 10V26H29V11H11V21H24V37Z;p4 M14 3V11M23 3V11M3 15H11M29 17H37M16 31H24;c1 33 25 4
stomach p1 M12 2V14Q13 20 20 11C36 -1 44 34 22 32Q9 27 9 37H3Q2 23 13 24L6 15V2Z;p4 M18 26Q34 30 30 15;c0 24 19 3
ear p0 M6 19C0 -4 42 -4 33 20L23 35Q11 42 11 28Z;p4 M11 15Q21 1 28 14L21 25Q18 31 15 26;c1 13 20 4
drop p1 M20 2C16 12 5 20 8 29C12 42 33 39 33 25Q32 19 20 2Z;p4 M13 25Q12 31 19 33;c0 24 24 4
blood e1 14 14 12 8;e0 14 14 6 3;e1 26 28 12 8;e0 26 28 6 3;c2 32 9 4
cell c0 20 20 18;p1 M11 13Q23 6 27 18Q30 31 14 28Q6 24 11 13Z;c2 19 20 4;c1 30 10 2;c1 9 29 2
cells c0 12 12 10;c1 12 12 5;c0 27 27 11;c1 29 26 6;c2 8 31 4;c1 31 7 3
tumor c0 12 14 9;c1 22 10 8;c0 30 20 8;c1 23 29 9;c2 12 26 8;c2 20 19 7;c3 19 18 2
node p4 M4 3L14 17L7 37M14 17L28 24L36 4M28 24L34 37;e1 14 17 8 10;e0 28 24 6 8;c2 12 14 3
dna p4 M9 2C9 14 31 26 31 38M31 2C31 14 9 26 9 38;p4 M10 5H30M13 11H27M17 16H23M17 24H23M13 29H27M10 35H30;c1 20 20 3
antibody p1 M3 7L9 2L20 15L31 2L37 7L24 22V37H16V22Z;p4 M20 17V35M9 13L15 8M25 8L31 13;c0 20 21 3
virus p4 M20 1V39M1 20H39M6 6L34 34M34 6L6 34;c0 20 20 13;c1 16 16 4;c2 25 23 3;c1 16 26 2;c1 20 3 2;c1 37 20 2;c1 3 20 2;c1 20 37 2
bacteria r1 5 4 22 9 4;r0 20 18 10 19 5;r1 4 21 10 15 5;p4 M27 8Q37 4 37 15M30 29Q37 25 37 35M9 25V30M12 8H19
wave p4 M1 24H6Q9 18 12 24H15L17 27L19 6L21 31L23 24H26Q30 14 34 24H39;p4 M3 10H9M31 10H37M3 34H9
pulse p4 M1 30H4C6 30 7 9 10 9C12 9 13 18 15 20C17 21 18 17 20 19C22 22 23 30 26 30C28 30 29 9 32 9C34 9 35 18 37 20L39 19;p4 M2 35H38;c1 10 9 2
flow p4 M2 21H38M5 4V36;p1 M5 21C8 6 16 5 35 21C25 34 11 35 5 21Z;p4 M12 10V21M19 21V31
gas p4 M2 32H38M4 4V32;p1 M6 28L10 11L19 8V28L25 28L28 11L37 8V28Z;p4 M7 17H38
dial c3 20 20 17;p4 M7 20H11M20 7V11M29 20H33M11 11L14 14;p2 M18 20L30 10L22 23Z;c1 20 21 3;r0 14 27 12 4 1
cold p4 M20 2V38M4 11L36 29M4 29L36 11;p4 M14 6L20 11L26 6M14 34L20 29L26 34M6 18L12 15L11 8M29 32L28 25L34 22;c1 20 20 4
heat p1 M19 2Q39 20 31 32Q19 44 7 30Q2 23 12 12L16 20Z;p0 M20 18Q32 33 20 35Q10 34 20 18Z;p4 M20 26V32
time c3 20 21 17;p4 M20 8V21L30 26M7 21H10M30 21H33M20 31V34;c1 20 21 3;r1 15 1 10 4 1
person c1 20 9 7;p0 M4 37V30Q4 18 20 18Q36 18 36 30V37Z;p4 M12 29V37M28 29V37M14 19L20 26L26 19
group c0 9 12 6;c0 31 12 6;r1 2 20 36 13 6;c1 20 9 7;r0 11 18 18 20 7
shield p0 M3 8L20 2L37 8Q37 31 20 38Q3 31 3 8Z;p1 M9 20L13 16L18 21L28 11L32 15L18 29Z;p4 M20 5L32 9
alert p0 M20 2L39 36H1Z;r2 18 13 4 12 2;c2 20 30 2
check c0 20 20 17;p1 M7 20L12 15L18 21L28 10L33 15L18 30Z;p4 M12 33Q20 37 29 32
target c0 20 20 16;c3 20 20 10;c1 20 20 5;p4 M20 1V12M20 28V39M1 20H12M28 20H39
bolt p1 M20 2H33L23 16H35L10 38L17 23H6Z;p4 M4 5L10 11M36 30L30 26M4 13L8 15;c0 21 19 2
radio c1 20 20 4;p4 M14 13Q7 20 14 27M26 13Q33 20 26 27;p4 M9 8Q-2 20 9 32M31 8Q42 20 31 32;p4 M5 4Q-7 20 5 36M35 4Q47 20 35 36

vial p0 M13 13V9H27V13L31 17V35Q31 38 28 38H12Q9 38 9 35V17Z;r2 11 4 18 5 1;r1 14 1 12 3 1;r1 11 24 18 12 2;p4 M13 18H19M13 21H17
tube r0 12 4 16 34 8;r2 10 2 20 7 1;r1 15 18 10 16 5;p4 M13 12H19M13 15H17
bag r0 6 5 28 30 5;r1 9 18 22 13 3;c3 20 10 3;p4 M15 35V39M25 35V39M9 22H16M9 26H14
syringe p0 M6 26L25 7L33 15L14 34Z;p1 M9 26L18 17L23 22L14 31Z;p4 M2 38L10 30M21 4L36 19M29 11L36 4M32 1L39 8M20 12L23 15
pill c0 14 14 12;p4 M6 22L22 6;r1 18 22 20 13 6;p4 M28 22V35
capsule r0 10 2 20 36 10;p1 M10 20H30V28Q30 38 20 38Q10 38 10 28Z;p4 M14 15V11M14 24H26
patch r0 3 3 34 34 5;r1 10 10 20 20 3;p4 M6 8H9M31 32H34M14 15H26M14 20H26M14 25H26
swab p4 M4 36L28 12M6 38L30 14;p0 M21 13Q32 -3 37 4Q42 10 26 19Z;p4 M27 9L32 14M24 13L29 17
slide r0 2 9 36 22 2;r1 2 9 9 22 1;e3 23 20 9 7;c1 21 18 3;c2 26 22 2
chip r0 3 3 34 34 3;p4 M10 10H29V20H10V30H29M20 10V20;c1 10 10 4;c2 29 30 4;c3 20 20 3
strip r0 13 2 14 36 2;r1 15 4 10 7 1;r2 15 13 10 7 1;r1 15 22 10 7 1;p4 M17 34H23
dots c1 8 8 4;c0 20 8 4;c1 32 8 4;c0 8 20 4;c2 20 20 4;c0 32 20 4;c1 8 32 4;c0 20 32 4;c1 32 32 4
scope p4 M4 6V18Q4 34 20 24Q25 20 25 9M14 27Q14 43 32 33V23;c1 5 6 3;c1 24 6 3;c0 32 19 6;c2 32 19 3
mask p0 M4 12L20 5L36 12L33 29L20 36L7 29Z;p4 M4 12Q-3 27 7 29M36 12Q43 27 33 29M10 16H30M11 21H29M13 26H27;c1 20 11 2
glove p0 M10 38L9 29L2 17Q1 11 10 19V6Q12 2 15 6V3Q18 0 21 4V6Q24 1 27 6V10Q33 5 33 12V25L28 38Z;p4 M15 6V16M21 6V16M27 10V17;r1 9 32 21 6 1
home p0 M6 17L20 5L34 17V36H6Z;p1 M1 17L20 1L39 17L35 21L20 9L5 21Z;r3 16 23 8 13 1
bed r0 2 20 36 10 2;r1 4 12 12 8 4;r1 16 15 20 5 2;p4 M3 6V36M37 12V36
phone r0 9 1 22 38 4;r3 12 7 16 23 1;c2 20 34 2;p4 M16 4H24M14 20H18L20 14L23 23L26 20
chart p4 M3 3V36H38;r0 7 23 7 12 1;r1 18 15 7 20 1;r2 29 5 7 30 1
list r0 6 5 28 33 2;r1 13 2 14 7 2;p4 M16 15H29M16 23H29M16 31H29;c1 11 15 2;c1 11 23 2;c2 11 31 2
blind p0 M2 11Q20 6 38 11V26Q30 35 20 23Q10 35 2 26Z;p4 M6 16H34M7 21H14M26 21H33;p1 M2 8L5 5L38 32L35 35Z
random p4 M2 10H10L30 30H38M2 30H10L30 10H38;p1 M30 4L39 10L30 16Z;p1 M30 24L39 30L30 36Z;c0 6 10 4;c1 6 30 4
cross p1 M14 3H26V14H37V26H26V37H14V26H3V14H14Z;p4 M18 7H22M7 18V22;c0 20 20 4
coil p4 M3 20H9C9 0 18 0 18 20C18 40 9 40 9 20C9 0 25 0 25 20C25 40 16 40 16 20C16 0 32 0 32 20C32 40 23 40 23 20H38;c1 4 20 3;c1 36 20 3
mesh r0 2 10 36 20 5;p4 M3 15L14 30L26 10L37 25M3 25L14 10L26 30L37 15;p4 M10 10L22 30M18 10L30 30M10 30L22 10M18 30L30 10
beam p0 M16 10L2 36H38L24 10Z;r1 10 2 20 10 2;p4 M20 13V32M16 18L10 31M24 18L30 31
needle p1 M4 30L25 9L31 15L10 36Z;p4 M28 12L38 2L35 11L31 15M18 16L23 11L25 13L20 18M11 25L15 29;r0 2 29 7 7 1
lens c0 16 16 13;c3 16 16 9;p1 M23 27L27 23L39 35L35 39Z;p4 M11 16H21M16 11V21
sound p1 M2 15H9L18 6V34L9 25H2Z;p4 M22 14Q29 20 22 26;p4 M26 9Q38 20 26 31;p4 M31 4Q47 20 31 36
shoe p0 M5 7H18L22 20L36 26Q42 34 32 34H4Z;r1 3 30 35 6 2;p4 M14 17L21 14M17 22L23 19M22 25L27 22
wheel c0 20 20 17;c3 20 20 13;p4 M7 20H33M20 7V33M11 11L29 29M11 29L29 11;c1 20 20 4
"""

FRAMES = """
bore r0 1 5 72 72 25;c1 37 39 31;c0 37 39 27;c3 37 39 23;@17 19;r2 53 70 26 16 3;p0 M26 59H51L89 74H44Z;p4 M44 74V79H89V74M10 14H17M10 39H14M60 39H64M37 12V16;c1 63 12 3
ct r2 12 70 65 15 3;c0 44 38 36;c3 44 38 25;r2 38 4 12 6 1;p4 M23 58Q44 72 65 58M44 10L26 57M44 10L62 57;@24 18;p1 M32 63H56L72 86H16Z;p4 M27 80H61
pet e0 29 42 26 39;e1 39 42 26 39;e3 39 42 20 29;p4 M17 8L26 11M7 22L17 26M3 41H13M7 61L18 58M17 76L27 72M23 26L55 58;c2 23 26 3;c2 55 58 3;r0 30 54 58 8 3;r2 67 62 9 21 2;@49 9
sonic p0 M31 19L5 73Q45 96 85 73L59 19Q45 25 31 19Z;p4 M12 68Q45 87 78 68M22 57Q45 71 68 57;r1 36 2 18 11 3;p2 M29 13Q45 23 61 13L57 18Q45 26 33 18Z;p4 M38 28Q45 32 52 28;@25 36
film r0 10 2 70 85 3;r2 16 9 58 68 2;r3 21 14 48 48 6;@25 18;p4 M23 69H44M49 69H59M23 73H36;r1 65 66 6 7 1
scope r1 6 5 18 41 6;r0 2 10 27 10 3;c3 15 28 6;c2 15 28 3;p4 M13 46V67C13 92 67 95 67 62M17 46V67C17 87 63 90 63 62;r1 59 53 12 12 2;c0 64 31 25;@44 11
lens p1 M10 88L2 80L34 43L46 55Z;c0 54 35 33;c2 54 35 27;c3 54 35 23;@34 15;p4 M9 72L18 81M13 68L22 77M17 64L26 73
arm r1 5 3 14 77 4;r2 3 79 82 8 3;r0 12 8 55 11 3;r1 36 16 36 9 2;p4 M36 25L26 66M72 25L82 66;r0 19 66 69 8 2;@34 26;c3 12 43 4
probe p4 M18 5Q45 1 49 22;p0 M12 6H26L24 44L35 55L3 61L10 45Z;p1 M3 61L35 55L36 65L4 71Z;p4 M8 76L33 71M14 81L30 78;c1 18 19 4;@49 28
scan r0 3 2 83 63 6;r3 9 8 71 50 3;@13 13;r2 56 11 19 7 1;p4 M57 26H75M57 32H68M57 38H73M57 44H64;r1 35 65 19 14 2;r0 19 79 51 7 3
cassette r0 2 41 86 38 10;r3 9 51 41 17 4;r2 20 52 3 15 1;r0 36 52 3 15 1;c3 69 60 10;c1 69 60 5;p4 M57 60H51L54 57M51 60L54 63M11 73H44M67 44V39;@48 0
meter r0 6 3 56 69 12;r3 12 11 44 32 4;r1 16 17 24 8 2;p4 M16 32H48M16 36H34M43 19H50M43 23H48;c1 22 55 6;c2 39 55 5;r1 23 72 15 16 1;r2 26 82 9 5 1;@49 44
clip r1 3 39 84 31 15;p0 M3 43L12 9Q16 3 28 5L77 15Q87 17 87 43Z;c2 17 44 8;r3 26 14 40 21 4;p4 M29 30H33C35 30 36 17 39 17C41 17 42 24 44 24C46 24 47 21 49 23C51 25 52 30 55 30H62;@47 48
reader r0 2 7 85 74 9;r3 9 14 48 48 4;@13 18;r1 64 15 15 34 4;c3 71 23 4;c2 71 39 4;r2 18 69 53 5 2
card r0 2 12 86 65 4;r1 3 13 17 63 2;r3 26 20 54 48 3;@32 24;p4 M7 22H16M7 29H14M7 36H16M30 72H60
sample r0 6 12 32 73 15;r2 3 6 38 15 3;p1 M10 47H34V70Q22 91 10 70Z;p4 M10 28H21M10 35H16M10 42H21M10 53H16M10 60H21;@48 30
chip r0 2 5 86 80 6;p4 M16 20H33V69H16M16 44H44M24 20V44M33 56H58V74H75;c1 16 20 7;c3 16 44 6;c2 16 69 7;c1 75 74 5;r3 42 13 41 42 3;@43 14
well e0 45 58 42 25;r0 3 36 84 23 5;e1 45 36 42 25;e3 45 36 37 21;@25 16;p4 M8 54Q45 83 82 54M12 61V67M19 65V72
strip r0 15 2 22 86 3;r1 18 6 16 15 1;r2 18 24 16 14 1;r1 18 41 16 14 1;p4 M19 62H33M19 68H33M19 74H33;@48 21
bench p0 M3 68L13 16Q14 8 21 8H69Q76 8 77 16L87 68Z;r1 3 66 84 16 4;r3 21 14 48 47 4;@25 18;r2 18 71 35 6 2;c3 75 74 4
biopsy r0 3 58 84 28 4;r1 3 58 84 8 2;p4 M9 75H22M29 81H39M13 81H17;p2 M8 7L17 2L39 35L30 41Z;p4 M34 38L53 73M28 44L42 35;r0 16 12 8 6 2;@49 14
slide r0 2 21 86 48 2;r1 2 21 21 48 2;r3 34 23 45 44 2;@36 25;p4 M7 28H18M7 34H16M7 40H18M7 55V63M12 55V63M17 55V63
block p1 M3 29L18 10H87L73 29Z;p2 M73 29L87 10V62L73 80Z;r0 3 29 70 51 1;@18 34;p4 M18 16H70M14 21H66M10 26H62M8 35V73
micro p0 M34 25Q2 55 37 75H53Q16 51 48 33Z;r1 25 7 15 36 3;r2 27 2 11 7 1;r2 29 43 7 10 1;r1 18 58 44 6 2;r0 7 76 73 10 4;c1 19 49 7;@49 14
blade r0 3 63 83 21 4;r1 6 10 23 53 4;c3 17 23 8;c2 17 23 3;p2 M29 54L86 43L73 60H29Z;p1 M34 52Q44 42 54 48Q64 54 74 44L78 48Q66 59 54 53Q44 47 36 55Z;p4 M12 72H44;@43 3
syringe p4 M12 13L29 30M3 22L22 3M17 39L39 17M60 60L86 86L83 80;p0 M19 37L37 19L70 52L52 70Z;p1 M37 51L51 37L66 52L52 66Z;p4 M32 27L38 33M38 33L42 37M45 40L50 45;r2 56 56 9 9 2;@48 0
jar r0 8 12 74 73 10;r2 5 5 80 16 3;r1 13 39 64 40 5;r3 23 31 44 44 5;@25 33;p4 M14 10V16M21 10V16M28 10V16M35 10V16M42 10V16M49 10V16M56 10V16M63 10V16M70 10V16

artery p0 M2 21Q45 34 88 21V69Q45 56 2 69Z;p3 M2 30Q45 43 88 30V60Q45 47 2 60Z;e1 12 43 8 4;e1 76 49 8 4;p4 M3 25L18 29M70 62L86 65;@25 25
line p4 M6 22H40C95 22 100 77 52 77H19M6 28H40C88 28 93 71 52 71H19;r1 2 16 25 18 4;r2 20 15 8 20 2;r0 6 68 17 12 3;p4 M12 20V30M16 20V30M32 71V77M39 71V77;@18 30
tool p0 M3 73L41 35L55 49L17 87Z;p1 M3 73L31 45L45 59L17 87Z;p4 M14 72L20 78M20 66L26 72M26 60L32 66M32 54L38 60;p2 M45 39L51 33L57 39L51 45Z;@48 1
implant r0 5 18 48 56 16;r1 11 5 36 16 6;c3 20 13 3;c3 38 13 3;p4 M20 10C20 1 68 1 68 24C68 38 56 44 50 44M38 10C38 3 82 4 82 32C82 50 68 68 52 78;c2 52 78 3;r2 14 38 22 6 2;p4 M14 52H29M14 58H24;@47 43
forceps c0 15 70 12;c3 15 70 7;c0 53 70 12;c3 53 70 7;p1 M18 58L43 9L42 27L24 62Z;p1 M45 61L21 10L23 28L50 58Z;c2 33 40 4;@48 1
bag r0 4 4 48 54 9;r3 18 8 20 5 2;r1 9 24 38 30 5;r2 22 57 12 6 2;r3 22 63 12 19 4;r1 23 73 10 8 2;c2 28 68 2;p4 M14 31H26M14 39H22M14 47H26M28 82V87H66V73;@49 31
pump r2 13 2 7 86 2;r0 3 12 54 59 5;r3 9 18 42 20 2;r1 10 43 32 20 3;c3 20 53 6;c2 33 53 4;p4 M14 28H23L28 23L34 33L39 28H46M41 71V84H75V73;@48 35
pen r0 12 8 22 65 5;r1 12 3 22 21 4;r3 16 30 14 26 2;r2 16 72 14 8 1;p4 M23 80V89M16 36H23M16 42H20M16 48H23M17 61H29;@45 25
inhaler r2 8 4 28 48 5;p0 M4 24H40V58H66V82H4Z;r1 56 57 14 26 3;r1 10 32 24 12 3;p4 M13 10H32M13 16H32M11 66H31M11 72H31M72 68L86 60M72 70H88M72 72L86 80;@48 9
spray r0 8 35 38 51 7;r1 5 31 44 10 3;r2 20 19 14 12 2;p0 M17 19V10H54V18Z;r1 13 53 28 20 3;p4 M59 14L80 5M59 15L84 15M59 16L80 25;@48 39
patch r0 4 4 81 81 13;r3 12 12 65 65 9;r0 21 21 47 47 6;@25 25;p1 M85 52V72Q85 85 72 85H52Z;p4 M18 16H30M16 22V33M45 81H32
blister r0 3 6 84 78 5;r1 9 13 23 28 11;r3 9 48 23 28 11;r3 39 17 42 54 12;@40 23;p4 M10 27H31M10 62H31M35 8V82M44 76H76
mask p0 M13 63L30 14Q44 -5 57 14L78 63Q47 91 13 63Z;p4 M21 39Q2 31 3 51L14 62M68 39Q88 31 87 51L77 62;r1 36 72 17 14 3;r2 32 75 25 6 2;p4 M36 12H51;@25 25
cart r0 5 4 65 69 6;r3 10 10 54 31 3;p4 M13 29H19Q22 24 25 29H27L29 32L31 15L33 34L35 29H38Q42 21 46 29H60;r1 11 49 24 16 3;c2 19 57 5;c1 18 80 6;c1 58 80 6;@47 40
bed r0 2 50 86 18 5;r1 4 36 26 14 7;r0 30 41 55 9 3;r2 3 19 5 55 2;c1 12 77 6;c1 77 77 6;p4 M12 68V71M77 68V71M23 57H65;@42 1
watch r1 28 2 34 86 5;r0 15 17 60 56 13;r3 21 23 48 44 9;@25 25;r2 75 31 6 14 2;p4 M33 8H57M33 12H57M33 79H57M33 83H57
phone r0 16 2 58 86 9;r3 21 13 48 60 3;@25 22;r2 35 6 20 3 1;c1 45 80 4;p4 M28 67H41M46 67H57M12 20V32
dial c0 33 34 31;c3 33 34 25;p4 M13 34H19M33 14V20M47 20L43 24M19 20L23 24;p2 M31 32L48 25L35 36Z;c1 33 34 4;r1 25 65 16 11 2;p4 M33 76Q33 88 56 85;@48 43
plot p4 M8 5V80H87M4 20H8M4 40H8M4 60H8M25 80V85M45 80V85M65 80V85;@12 6 1.8
trial c0 14 31 8;c1 14 51 8;c0 30 41 8;p4 M38 41H45L40 36M45 41L40 46;@48 21;r1 9 68 26 6 3
clipboard r0 10 8 70 79 5;r1 28 3 34 13 3;r3 16 20 58 60 2;@25 21;p4 M23 68H66M23 74H52;c3 45 9 3
beam r0 3 3 16 80 5;r1 12 3 59 16 4;r2 38 19 25 10 2;p0 M42 29L24 73H78L59 29Z;r1 21 73 65 8 2;c3 11 33 4;p4 M51 30V42M51 62V72M33 52H41M61 52H69;@31 32
cooler r0 3 27 84 58 5;r1 1 19 88 14 3;p4 M23 19V6H67V19M28 19V11H62V19;r2 10 26 9 15 2;r2 71 26 9 15 2;@25 38
room r0 5 4 80 82 2;r3 13 11 46 75 1;r1 64 13 16 29 1;c2 52 62 3;p4 M67 20H77M67 26H77M67 32H77M18 78H54;@16 17
ring c0 45 45 35;c3 45 45 26;@25 25;c1 45 9 7;c1 45 81 7;c1 9 45 7;c1 81 45 7;c2 20 20 6;c2 70 70 6;c2 20 70 6;c2 70 20 6
"""

ART += """
blade p0 M1 37L12 20L36 2Q38 23 9 39Z;p4 M8 34L31 10M12 36L19 31;c1 14 27 2
punch p0 M2 32L26 6L36 16L10 39Z;e1 31 11 7 7;c3 31 11 4;p4 M9 25L17 33
loop p4 M1 38L14 25C3 4 38 -7 37 11Q36 29 14 25M4 39L17 26;c1 13 26 3;c0 28 12 4
fork p1 M1 33L14 20L11 7L15 3L20 18L35 4L38 8L21 25L8 39Z;p4 M8 32L17 23;c3 17 22 2
hook p0 M1 34L24 11Q36 -1 38 12Q37 22 27 20Q37 11 29 13L6 39Z;p4 M8 31L24 15;c1 29 9 2
clip p1 M4 5H11V26Q20 37 29 26V5H36V28Q20 48 4 28Z;p4 M4 10H11M29 10H36M4 15H11M29 15H36;c0 20 30 3
staple p1 M3 34V5H37V34L32 29V11H8V29Z;p4 M12 6V10M18 6V10M24 6V10;r0 15 18 10 5 2
suture p4 M3 3Q37 5 25 23C13 41 3 9 26 11Q39 12 37 37;p1 M4 6Q0 36 31 36Q2 44 4 6Z;c1 5 6 2
balloon p4 M1 20H39;p1 M3 20L11 11H29L37 20L29 29H11Z;p4 M6 20H34M12 12V28M28 12V28
fan p1 M2 36L19 9L22 10L30 32Z;p4 M6 33L19 14M12 33L20 15M19 32L21 16M25 31L22 15;c0 20 8 5
plaque p0 M1 9H39V31H1Z;p2 M2 10Q17 32 29 10Z;p1 M9 30Q23 16 38 30Z;p4 M2 22H36
layer p0 M2 11L20 3L38 11L20 19Z;p1 M2 19L20 27L38 19V25L20 33L2 25Z;p4 M2 15L20 23L38 15M2 30L20 38L38 30
fish e0 20 20 18 15;c2 13 16 3;c3 20 21 3;c2 27 16 3;c3 12 24 3;c1 28 24 3
fiber p4 M3 5Q20 25 37 5M3 12Q20 32 37 12M3 19Q20 39 37 19M3 26Q20 46 37 26;c1 13 17 3;c2 28 28 3
globule c0 20 20 17;c1 13 14 6;c1 26 22 8;c2 13 28 3;c2 26 10 2
mist c0 7 30 5;c1 19 21 4;c0 10 10 3;c1 30 7 3;c2 32 28 3;c1 23 34 2
suppository p0 M10 37V17Q10 10 20 2Q30 10 30 17V37Z;r1 10 29 20 8 1;p4 M15 22V16L19 11
micro p0 M2 5H38V13H2Z;p1 M3 13L7 35L11 13Z;p1 M12 13L16 35L20 13Z;p1 M21 13L25 35L29 13Z;p1 M30 13L34 35L38 13Z
km p4 M1 3H11V8H20V14H29V19H38;p4 M1 3H7V13H14V22H23V31H38
forest p4 M24 1V37
waterfall p4 M1 18H39
swimmer r0 1 2 32 5 1;r1 1 11 26 5 1;r0 1 20 20 5 1;r1 1 29 13 5 1;c2 17 4 2;c2 11 13 2;c2 8 22 2;p4 M34 2L38 4L34 7M28 11L32 13L28 16
spider p4 M1 19H38
steps r0 2 28 10 8 1;r1 14 17 10 8 1;r2 26 6 10 8 1;p4 M3 25H12V14H24V3H37;c1 6 21 2
three c1 5 32 2;c1 11 32 2;c1 17 32 2;c0 13 20 2;c0 19 20 2;c0 25 20 2;c2 21 8 2;c2 27 8 2;c2 33 8 2;p4 M3 36H21V25H29V13H38
basket p4 M6 8L20 29L34 8M20 8V29;c0 6 8 5;c1 20 8 5;r2 29 3 10 10 2;r1 12 26 16 10 5
umbrella p4 M6 32L20 10L34 32M20 10V32;c1 20 9 7;r0 1 27 10 10 2;r1 15 27 10 10 2;r2 29 27 10 10 2
parallel r0 2 6 35 9 4;r1 2 25 35 9 4;p4 M12 6V15M12 25V34M23 6V15M23 25V34;c3 32 10 2;c3 32 29 2
adaptive p4 M4 20L17 7H36M4 20L17 33H25M4 20H36;c1 5 20 4;c0 32 7 6;c2 32 20 4;p4 M22 30L28 36M22 36L28 30
up p4 M2 35H38M3 35V4M4 33C14 33 18 30 22 19C26 8 30 6 37 6M4 23H37;c0 16 30 2;c1 22 19 3;c2 31 7 2
down p4 M2 35H38M3 35V4M4 6L15 16L23 28L36 32;c0 15 16 3;c1 23 28 3;c2 36 32 3
clear c4 20 20 17;p4 M6 8L34 32M34 8L6 32;c0 20 20 5;c3 20 20 2
small c4 20 20 17;c1 20 20 8;c2 20 20 3;p4 M1 20H10M30 20H39M20 1V10M20 30V39
"""

# Frame, clinical context, then subject keys with optional display names.
CATALOG = """
#medical_imaging Medical Imaging Modalities
bore MRI brain heart spine joint liver
ct CT lung brain vessel:angiography kidney bone
pet Nuclear_imaging lesion:PET_avid_lesion heart:cardiac_SPECT brain:brain_PET bone:bone_scintigraphy thyroid:thyroid_scan
sonic Ultrasound fetus heart:echocardiography vessel:Doppler liver thyroid
film Radiography lung:chest bone:fracture spine joint breast:mammography
scope Flexible_endoscopy stomach:gastroscopy colon:colonoscopy lung:bronchoscopy lesion:laparoscopy vessel:angioscopy
lens Optical_imaging skin:dermoscopy eye:fundoscopy layer:retinal_OCT ear:otoscopy cell:confocal_microscopy
arm Imaging_table bone:DEXA vessel:fluoroscopy breast:compression_plate joint:arthrography spine:myelography
probe Imaging_probe eye:ocular_ultrasound skin:high_frequency_ultrasound kidney:renal_ultrasound flow:spectral_Doppler lesion:elastography
scan Image_review activation:functional_MRI heart:cardiac_gating liver:hepatic_volumetry target:lesion_localization layer:multiplanar_reconstruction
#point_of_care_dx Point-of-Care and Molecular Diagnostics
cassette Lateral_flow drop:whole_blood swab:rapid_antigen antibody:serology tube:urine_test virus:viral_antigen
meter Handheld_meter drop:glucometer blood:hemoglobin strip:ketone_testing time:clotting_time chip:electrolyte_testing
clip Pulse_oximeter pulse:plethysmography heart:pulse_rate radio:wireless_transfer alert:desaturation time:overnight_recording
reader Bedside_analyzer gas:capnography flow:breathalyzer dial:blood_gas wave:ECG pulse:pulse_wave
card Specimen_card dots:dried_blood_spots strip:urinalysis slide:smear chip:microfluidic_assay drop:saliva_collection
sample Specimen_tube swab:nasal_swab blood:venous_blood drop:saliva bacteria:urine_culture cell:buccal_cells
chip Diagnostic_cartridge dots:digital_PCR dna:nucleic_acid_detection antibody:immunoassay heat:isothermal_LAMP cells:cell_counting
well Rapid_assay bacteria:growth_readout dots:agglutination antibody:antibody_binding globule:latex_particles blood:hemagglutination
strip Test_strip drop:capillary_blood tube:urine vial:control_solution time:timed_readout phone:camera_readout
bench Portable_reader dna:PCR_amplification virus:viral_panel blood:hematocrit cells:leukocyte_count up:fluorescence_kinetics
#pathology_biopsy Pathology Histology and Biopsy
biopsy Tissue_sampling needle:core_needle punch:punch_biopsy blade:shave_biopsy loop:loop_excision hook:hook_wire_localization
slide Histology cells:hematoxylin_and_eosin antibody:immunohistochemistry fish:FISH dots:tissue_microarray cell:cytology_smear
block Embedded_tissue layer:FFPE_block skin:Mohs_margin tumor:tumor_block bone:decalcified_bone needle:core_biopsy
micro Microscopy blood:peripheral_smear cells:cytology bacteria:Gram_stain fiber:collagen_stain fish:fluorescence
blade Sectioning cold:frozen_section layer:microtome_ribbon skin:skin_section tumor:tumor_margin bone:hard_tissue
syringe Aspiration cell:fine_needle bone:marrow thyroid:thyroid_nodule breast:breast_cyst node:lymph_node
jar Specimen_fixation colon:colon_resection liver:liver_wedge kidney:nephrectomy lung:lung_wedge lesion:excised_lesion
sample Liquid_biopsy dna:circulating_DNA tumor:circulating_tumor_cells globule:extracellular_vesicles antibody:protein_biomarker chip:cell_capture
bench Slide_scanner slide:whole_slide dots:array_scan layer:focal_stack target:region_selection lens:optical_zoom
scan Digital_pathology tumor:tumor_segmentation cells:nuclear_counting fiber:fibrosis_review skin:margin_review fish:signal_counting
#surgical_interventional Surgical and Interventional Devices
artery Endovascular mesh:stent balloon:angioplasty coil:embolization plaque:stenosis needle:arterial_access
line Catheter balloon:balloon_tip mesh:stent_delivery coil:coiled_tip hook:curved_tip fork:bifurcated_tip
tool Surgical_tip blade:scalpel punch:trocar loop:snare jaw:dissector hook:retractor
implant Implanted_device wave:pacemaker bolt:cardioverter_defibrillator ear:cochlear_implant eye:retinal_implant brain:neurostimulator
forceps Surgical_closure clip:hemostatic_clip staple:skin_staple suture:suture needle:needle_holder vessel:vessel_clamp
probe Ablation heat:thermal cold:cryoablation radio:radiofrequency bolt:electroporation beam:laser
syringe Guided_injection spine:epidural joint:intra_articular vessel:intravascular eye:intravitreal lesion:intralesional
scope Operative_endoscopy loop:polypectomy clip:clip_placement needle:needle_sampling mesh:stent_placement blade:incision
ring Surgical_graft vessel:vascular_patch skin:skin_graft bone:bone_graft eye:corneal_graft mesh:hernia_mesh
pump Surgical_support brain:ventricular_shunt heart:ventricular_assist blood:cell_salvage drop:irrigation fan:suction_control
#drug_delivery_clinical Clinical Drug Delivery and Formulations
bag IV_infusion drop:crystalloid blood:red_cells vial:drug_admixture globule:lipid_emulsion time:intermittent
pump Infusion_control time:timed_infusion dial:flow_control syringe:syringe_pump bag:volumetric_pump alert:occlusion_alarm
line Venous_access bag:IV_tubing needle:port_access vessel:PICC dial:pressure_line clip:line_clamp
pen Injection_pen needle:autoinjector vial:refill_cartridge dial:dose_selector shield:needle_guard radio:connected_pen
inhaler Inhalation mist:metered_dose capsule:dry_powder lung:pulmonary_delivery flow:inspiratory_flow time:dose_reminder
spray Dispenser mist:nasal_spray drop:eye_drops skin:topical_spray globule:foam pump_tip:metered_pump
patch Transdermal_delivery micro:microneedle_array layer:matrix_patch globule:reservoir_patch heat:heat_activated_patch bolt:iontophoresis
blister Unit_dose pill:scored_tablet capsule:oral_capsule layer:enteric_coating suppository:rectal_suppository dots:granules
mask Nebulizer mist:aerosol vial:solution mesh:vibrating_mesh lung:inhalation tube:medication_chamber
syringe Injectable_formulation capsule:depot_implant globule:liposomes dots:microspheres layer:hydrogel drop:aqueous_solution
#icu_monitoring Hospital ICU and Patient Monitoring
cart Intensive_care lung:ventilator circuit:ECMO kidney:dialysis bolt:defibrillator heat:blood_warmer
scan Bedside_monitor wave:ECG gas:capnography pulse:plethysmography flow:respiratory_flow dial:arterial_pressure
bed Hospital_bed person:inpatient radio:telemetry alert:fall_alarm mask:oxygen_support pole:infusion_pole
mask Respiratory_support airway:CPAP dial:pressure_support drop:humidification gas:exhaled_carbon_dioxide bag:oxygen_reservoir
watch Wearable_monitor pulse:pulse_wave radio:telemetry time:continuous_recording alert:threshold_alarm drop:hydration_tracking
dial Pressure_monitor vessel:arterial_line lung:airway_pressure brain:intracranial_pressure bag:pressure_infuser heart:central_venous_pressure
line Critical_care_line blood:extracorporeal_circuit lung:airway_tubing kidney:dialysis_access drop:drainage heart:cardiac_catheter
probe Bedside_probe blade:laryngoscope heart:cardiac_echo pulse:vascular_signal thermometer:temperature target:line_guidance
pump ICU_pump wheel:roller_pump kidney:ultrafiltration wave:circulatory_support heat:fluid_warming radio:remote_monitoring
room Hospital_unit cross:emergency_care bed:patient_room wave:coronary_care cold:cold_storage hand:hygiene_station

#clinical_trials Clinical Trial Design and Translational Endpoints
trial Trial_design random:randomization blind:double_blind basket:basket_trial umbrella:umbrella_trial adaptive:adaptive_trial
plot Outcome_plot km:Kaplan_Meier forest:forest_plot waterfall:waterfall_plot swimmer:swimmer_plot spider:spider_plot
clipboard Trial_document check:informed_consent alert:adverse_event_report person:case_report_form time:visit_schedule shield:safety_review
grouping Cohort_assignment parallel:parallel_arms crossover:crossover dots:stratification group:cluster_allocation person:individual_allocation
stairs Dose_finding three:3_plus_3 steps:dose_escalation down:dose_reduction alert:dose_limiting_toxicity target:recommended_dose
ring Trial_follow_up time:longitudinal_visits phone:remote_follow_up list:questionnaire heart:cardiac_endpoint check:completion
card Trial_endpoint chart:adverse_event_grading up:progression down:response wave:electrophysiology dial:physiologic_measurement
card Translational_endpoint tumor:tumor_burden antibody:immune_response pill:pharmacokinetics target:target_engagement time:serial_sampling
phone Electronic_trial list:patient_reported_outcome pill:medication_diary check:electronic_consent group:virtual_visit time:visit_reminder
scan Interim_analysis km:survival_curve forest:subgroup_effects adaptive:arm_selection chart:event_rates shield:safety_monitoring
#clinical_oncology Clinical Oncology and Hematology
beam Radiotherapy target:linear_accelerator bolt:proton_beam tumor:tumor_field brain:stereotactic breast:breast_field
tool Local_tumor_therapy dots:brachytherapy_seeds heat:thermal_ablation cold:cryotherapy beam:laser_ablation coil:embolization
bag Transfusion cells:stem_cell_transplant dots:platelet_concentrate cell:leukocyte_infusion antibody:immunotherapy bone:bone_marrow_transplant
cart Apheresis cell:leukapheresis dots:plateletpheresis drop:plasma_exchange blood:red_cell_exchange cells:stem_cell_collection
film Cancer_staging tumor:primary_T node:regional_N liver:distant_M nodule:pulmonary_metastasis brain:brain_metastasis
scan RECIST_review clear:complete_response small:partial_response stable:stable_disease up:progressive_disease lesion:target_lesion
micro Hematopathology tumor:blast_cluster bone:marrow_core dots:platelet_review cell:blast_morphology dna:cytogenetics
chip Molecular_oncology small:minimal_residual_disease tumor:tumor_profiling fish:gene_amplification target:actionable_variant group:patient_stratification
pet Oncologic_PET node:avid_node lung:lung_lesion met:skeletal_metastasis liver:hepatic_focus tumor:metabolic_tumor_volume
biopsy Tumor_sampling node:sentinel_lymph_node breast:breast_core lung:lung_nodule liver:hepatic_mass bone:marrow_trephine
#vaccines_infectious_clin Clinical Infectious Disease and Vaccination
cooler Cold_chain vial:vaccine_vial cold:frozen_transport dial:temperature_monitor time:transit_time alert:temperature_excursion
jar Vaccine_container syringe:multidose_vial globule:adjuvant_emulsion dots:particulate_antigen shield:sealed_stock cold:refrigerated_vial
ring Infection_control syringe:ring_vaccination person:index_case group:contact_tracing virus:exposure_cluster shield:community_protection
room Infection_precautions person:quarantine mask:respiratory_isolation glove:contact_precautions shield:protective_isolation fan:airflow_control
mask Protective_equipment filter:N95_respirator layer:filter_layer glove:PPE_set check:fit_check person:source_control
bench Biosafety_cabinet fan:directional_airflow mesh:air_filter glove:glove_handling vial:sample_containment shield:splash_barrier
well Clinical_microbiology disks:disk_susceptibility strip:gradient_strip clear:inhibition_zone colonies:colony_morphology cell:cell_culture
jar Clinical_culture blood:hemoculture_bottle bacteria:bacterial_growth swab:swab_transport tube:broth_sample time:time_to_positivity
plot Serology up:seroconversion_titer down:waning_titer parallel:paired_samples steps:dilution_series chart:antibody_levels
syringe Vaccination shield:immunization time:booster_dose group:mass_vaccination list:vaccination_record antibody:antibody_response
#rehab_digital_health Digital Health Biomarkers and Preventive Care
watch Smartwatch wave:ECG shoe:step_count heart:heart_rate dial:activity_gauge phone:phone_pairing
patch Wearable_sensor drop:continuous_glucose_monitor wave:ambulatory_ECG pulse:optical_pulse radio:wireless_patch time:wear_duration
ring Smart_ring pulse:pulse_sensor radio:wireless_sync shoe:activity_tracking thermometer:temperature_sensor wave:heart_rhythm
meter Preventive_testing flow:spirometer sound:audiometer eye:tonometer heart:cardiovascular_screening pulse:pulse_screening
tool Examination_instrument eye:ophthalmoscope ear:otoscope fork:tuning_fork hammer:reflex_hammer lens:magnifier
dial Clinical_examination scope:stethoscope cuff:sphygmomanometer eye:ocular_pressure sound:hearing_threshold flow:peak_flow
phone Mobile_health wave:remote_ECG drop:glucose_log heart:heart_rate_log shoe:walking_log shield:prevention_reminder
leg Mobility_aid shoe:prosthetic_foot joint:prosthetic_knee brace:orthotic_brace wheel:rolling_support fork:crutch
clipboard Preventive_visit eye:vision_screen ear:hearing_screen heart:cardiac_screen syringe:immunization_review shoe:mobility_assessment
reader Digital_biomarker shoe:gait_analysis eye:eye_tracking sound:voice_analysis time:reaction_time radio:proximity_sensing
"""
ART += """
hammer p1 M2 15L15 2L38 25L25 38Z;p4 M7 10L30 33M12 5L35 28;c0 19 20 4
hand p0 M3 20L14 25L32 18Q39 17 37 24L18 35H3Z;p1 M17 1Q3 17 17 17Q30 17 17 1Z;p4 M8 29H17L28 24
pump_tip r1 15 16 10 22 1;r0 3 4 30 12 3;p4 M33 10H38M18 22H22M18 27H22
"""
FRAMES += """
grouping c0 12 19 8;c0 32 19 8;c1 12 43 8;c1 32 43 8;p4 M12 52V68H70V60M32 52V68;@48 16
stairs r0 3 67 26 18 1;r1 29 54 26 31 1;r2 55 43 32 42 1;p4 M8 57L32 33M22 33H32V43;@45 2
leg p0 M14 3H44L38 35L31 48H21L13 35Z;r1 18 43 17 34 4;c2 26 44 8;c3 26 44 4;r0 14 72 42 13 5;p4 M18 10H40M18 16H39M23 57H30M23 63H30;@48 32
"""


def index(source):
    rows = [line.split(" ", 1) for line in source.splitlines() if line]
    assert len(dict(rows)) == len(rows)
    return dict(rows)


ART += """
thermometer r0 16 2 8 28 4;c1 20 30 8;r1 19 13 2 16 1;p4 M25 7H31M25 12H29M25 17H31
disks c0 10 15 8;c2 10 15 3;c0 28 24 11;c2 28 24 3;c2 11 31 3;c2 26 7 3
colonies c1 6 18 3;c2 12 10 2;c0 18 24 5;c1 25 16 4;c1 31 26 3;c2 12 30 2;c1 29 8 2
jaw p1 M1 35L12 12L30 3L17 17L9 39Z;p0 M8 35L25 24L37 7L32 29L12 39Z;c2 11 32 3
"""
ART += """
pole p4 M3 9V5H37V9M20 2V36M7 36H33;r0 4 9 10 16 2;r1 6 16 6 7 1;p4 M9 25V31H20;c2 8 37 2;c2 32 37 2
circuit p4 M6 12V6H33V31H7V24;r0 2 11 11 14 2;p4 M4 14L11 16L4 19L11 22;c1 24 30 8;c3 24 30 3;r1 26 9 12 11 3
airway p4 M2 7H13V28Q14 36 23 36H38M2 13H7V28Q7 41 23 40;r0 16 4 21 23 5;c3 26 15 8;p1 M26 19L31 11L24 14Z
cuff p1 M3 10L23 4L35 28L14 34Z;p0 M10 8L18 6L30 29L22 32Z;p4 M8 21Q-3 39 15 38H30;e1 33 36 5 3
brace p0 M5 2H32L26 19L34 38H8L12 19Z;r1 5 5 28 6 2;r1 7 28 27 6 2;r2 16 10 6 19 2;c3 19 19 5
crossover r1 1 5 14 10 2;r0 1 25 14 10 2;r0 25 5 14 10 2;r1 25 25 14 10 2;p4 M15 10L25 30M15 30L25 10
stable c0 10 20 8;c0 30 20 8;c1 10 20 4;c1 30 20 4;p4 M3 7H37M3 33H37
filter p0 M3 13L20 4L37 13L34 29L20 36L6 29Z;p4 M20 5V35M8 16L16 12M24 12L32 16;c1 28 24 5;c3 28 24 2
"""
subjects = index(ART)
subjects["activation"] = subjects["brain"] + ";c2 10 15 4;c2 28 27 4;c1 29 11 3"
subjects["nodule"] = subjects["lung"] + ";c2 31 28 4;c3 29 27 1"
subjects["met"] = subjects["bone"] + ";c2 23 19 4;c2 16 24 2"
frames = index(FRAMES)


def _render_special_subject(subject, x, y, s, p):
    """High-precision procedural renderers for subjects requiring exact mathematical physics or biostatistics."""
    f = kit.fmt
    sw_c = 1.35 if s >= 1.2 else 1.15
    sw_d = 1.05 if s >= 1.2 else 0.95
    if subject == "dna":
        return kit.bdna_helix(
            x + 20 * s, y + 3 * s, x + 20 * s, y + 37 * s,
            amp=9.5 * s, turns=1.45, p=p, groove_deg=130.0, n_rungs=9, sw=sw_c,
        )
    if subject == "fish":
        els = [
            kit.ellipse(x + 20 * s, y + 20 * s, 18 * s, 15 * s, fill=p["tint"], stroke=p["stroke"], sw=sw_c, role="contour")
        ]
        els.extend(kit.bdna_helix(
            x + 7 * s, y + 20 * s, x + 33 * s, y + 20 * s,
            amp=5.0 * s, turns=1.25, p=p, groove_deg=130.0, n_rungs=7, sw=1.05,
        ))
        els.extend([
            kit.circle(x + 14 * s, y + 16 * s, 2.4 * s, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"),
            kit.circle(x + 25 * s, y + 23 * s, 2.4 * s, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"),
            kit.circle(x + 20 * s, y + 17 * s, 2.0 * s, fill=kit.WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"),
        ])
        return els
    if subject == "km":
        # Kaplan-Meier: BOTH curves start at S(0)=1.0 top-left (1,3), monotonically non-increasing right-continuous steps + vertical censoring ticks
        arm1 = f"M {f(x+1*s)} {f(y+3*s)} H {f(x+11*s)} V {f(y+8*s)} H {f(x+20*s)} V {f(y+14*s)} H {f(x+29*s)} V {f(y+19*s)} H {f(x+38*s)}"
        arm2 = f"M {f(x+1*s)} {f(y+3*s)} H {f(x+7*s)} V {f(y+13*s)} H {f(x+14*s)} V {f(y+22*s)} H {f(x+23*s)} V {f(y+31*s)} H {f(x+38*s)}"
        ticks1 = " ".join(
            f"M {f(x+tx*s)} {f(y+(ty-2)*s)} V {f(y+(ty+2)*s)}"
            for tx, ty in ((15, 8), (25, 14), (34, 19))
        )
        ticks2 = " ".join(
            f"M {f(x+tx*s)} {f(y+(ty-2)*s)} V {f(y+(ty+2)*s)}"
            for tx, ty in ((10, 13), (18, 22), (30, 31))
        )
        return [
            kit.path(arm1, fill="none", stroke=p["stroke"], sw=sw_c, role="contour"),
            kit.path(arm2, fill="none", stroke=p["shade"], sw=sw_c, role="contour", dash="3.2 1.8"),
            kit.path(ticks1, fill="none", stroke=p["stroke"], sw=sw_d, role="detail"),
            kit.path(ticks2, fill="none", stroke=p["shade"], sw=sw_d, role="detail"),
            kit.circle(x + 1 * s, y + 3 * s, 1.4 * s, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"),
        ]
    if subject == "waterfall":
        # Waterfall: sorted positive (left, growth) to negative (right, shrinkage) with 0% baseline, +20% PD & -30% PR dashed lines
        els = [
            kit.line(x + 1 * s, y + 18 * s, x + 39 * s, y + 18 * s, stroke=p["stroke"], sw=1.1, role="detail"),
            kit.line(x + 1 * s, y + 12 * s, x + 39 * s, y + 12 * s, stroke=p["shade"], sw=0.95, role="detail", dash="2.5 2"),
            kit.line(x + 1 * s, y + 27 * s, x + 39 * s, y + 27 * s, stroke=p["shade"], sw=0.95, role="detail", dash="2.5 2"),
        ]
        bars = [
            (2, 4, 4, 14, p["shade"]),
            (7, 9, 4, 9, p["shade"]),
            (12, 14, 4, 4, p["tint"]),
            (17, 18, 4, 3, p["tint"]),
            (22, 18, 4, 9, p["base"]),
            (27, 18, 4, 13, p["base"]),
            (32, 18, 4, 17, p["base"]),
        ]
        for bx, by, bw, bh, fill in bars:
            els.append(kit.rect(x + bx * s, y + by * s, bw * s, bh * s, fill=fill, stroke=p["stroke"], sw=0.95, role="detail"))
        return els
    if subject == "forest":
        # Forest plot: dashed vertical null line (OR/HR=1), centered CI whiskers with end-caps, weight-scaled squares, consistent summary diamond
        whiskers = " ".join(
            f"M {f(x+x0*s)} {f(y+cy*s)} H {f(x+x1*s)} M {f(x+x0*s)} {f(y+(cy-1.4)*s)} V {f(y+(cy+1.4)*s)} M {f(x+x1*s)} {f(y+(cy-1.4)*s)} V {f(y+(cy+1.4)*s)}"
            for x0, x1, cy in ((4, 20, 6), (9, 23, 14), (6, 18, 22))
        )
        return [
            kit.line(x + 24 * s, y + 1 * s, x + 24 * s, y + 37 * s, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5 2"),
            kit.path(whiskers, fill="none", stroke=p["stroke"], sw=sw_d, role="detail"),
            kit.rect(x + 10 * s, y + 4 * s, 4 * s, 4 * s, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"),
            kit.rect(x + 13.5 * s, y + 11.5 * s, 5 * s, 5 * s, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"),
            kit.rect(x + 10 * s, y + 20 * s, 4 * s, 4 * s, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"),
            kit.polygon(
                [(x + 9 * s, y + 32 * s), (x + 14 * s, y + 29 * s), (x + 19 * s, y + 32 * s), (x + 14 * s, y + 35 * s)],
                fill=p["shade"], stroke=p["stroke"], sw=sw_d, role="contour",
            ),
        ]
    if subject == "spider":
        # Spider plot: longitudinal trajectories all starting at 0% baseline (1,19) with +20% PD / -30% PR reference lines
        refs = (
            f"M {f(x+1*s)} {f(y+13*s)} H {f(x+38*s)} "
            f"M {f(x+1*s)} {f(y+28*s)} H {f(x+38*s)}"
        )
        p_pd = f"M {f(x+1*s)} {f(y+19*s)} L {f(x+10*s)} {f(y+14*s)} L {f(x+22*s)} {f(y+10*s)} L {f(x+36*s)} {f(y+3*s)}"
        p_sd = f"M {f(x+1*s)} {f(y+19*s)} L {f(x+11*s)} {f(y+17*s)} L {f(x+23*s)} {f(y+22*s)} L {f(x+36*s)} {f(y+20*s)}"
        p_pr = f"M {f(x+1*s)} {f(y+19*s)} L {f(x+11*s)} {f(y+24*s)} L {f(x+23*s)} {f(y+29*s)} L {f(x+36*s)} {f(y+35*s)}"
        return [
            kit.line(x + 1 * s, y + 19 * s, x + 38 * s, y + 19 * s, stroke=p["stroke"], sw=1.0, role="detail"),
            kit.path(refs, fill="none", stroke=p["base"], sw=0.9, role="detail", dash="2.5 2"),
            kit.path(p_pd, fill="none", stroke=p["shade"], sw=sw_c, role="contour"),
            kit.path(p_sd, fill="none", stroke=p["base"], sw=sw_c, role="contour"),
            kit.path(p_pr, fill="none", stroke=p["stroke"], sw=sw_c, role="contour"),
            kit.circle(x + 22 * s, y + 10 * s, 1.8 * s, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"),
            kit.circle(x + 36 * s, y + 3 * s, 2.0 * s, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"),
            kit.circle(x + 23 * s, y + 29 * s, 1.8 * s, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"),
            kit.circle(x + 36 * s, y + 35 * s, 2.0 * s, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"),
        ]
    return None


def render(frame, subject, palette):
    p = kit.PALETTES[palette]
    colors = kit.palette_colors(palette) + [kit.WHITE_LUMEN, "none"]
    stroke = colors.pop(3)
    elements = []

    def draw(recipe, x=19, y=19, scale=1):
        for op in re.sub(r"(?<=\d)M", ";p4 M", recipe).split(";"):
            if op.startswith("@"):
                a, b, *zoom = map(float, op[1:].split())
                s = zoom[0] if zoom else 1
                special = _render_special_subject(subject, x + a, y + b, s, p)
                if special is not None:
                    elements.extend(special)
                else:
                    draw(subjects[subject], x + a, y + b, s)
                continue
            shape = op[0]
            fill = colors[int(op[1])]
            opts = dict(
                fill=fill,
                stroke=stroke,
                role="detail"
                if scale == 1 and (x != 19 or fill == "none")
                else "contour",
            )
            if shape == "p":
                axis = 0
                tokens = []
                for token in re.findall(r"[A-Z]|-?\d+", op[3:]):
                    if token.isalpha():
                        command = token
                        axis = int(command == "V")
                        tokens.append(token)
                    else:
                        tokens.append(kit.fmt((x, y)[axis] + scale * int(token)))
                        if command not in "HV":
                            axis = 1 - axis
                elements.append(kit.path(" ".join(tokens), **opts))
            else:
                a, b, *sizes = [scale * int(v) for v in op[3:].split()]
                if shape == "r":
                    opts["rx"] = sizes.pop()
                elements.append(
                    {"r": kit.rect, "e": kit.ellipse, "c": kit.circle}[shape](
                        x + a, y + b, *sizes, **opts
                    )
                )

    draw(frames[frame])
    return elements


def main():
    batches = []
    svgs = {}
    seen = {}
    prefix = "fs_ed_clin_"
    for line in CATALOG.splitlines():
        if not line:
            continue
        if line.startswith("#"):
            key, title = line[1:].split(" ", 1)
            number = 17 + len(batches)
            icons = []
            batches.append(dict(batch_id=f"eb{number}_{key}", title=title, icons=icons))
            continue
        frame, context, *items = line.split()
        assert len(items) == 5, line
        for item in items:
            symbol, _, label = item.partition(":")
            name = (label or symbol).replace("_", " ")
            title = context.replace("_", " ") + " (" + name + ")"
            iid = prefix + re.sub("[^a-z0-9]+", "_", title.lower()).strip("_")
            palette = list(kit.PALETTES)[(number + len(icons)) % 6]
            elements = render(frame, symbol, palette)
            assert 8 <= len(elements) <= 52, (iid, len(elements))
            geometry = re.sub("#[A-F0-9]{6}", "", "".join(elements))
            assert geometry not in seen, (iid, seen.get(geometry))
            seen[geometry] = iid
            svgs[iid] = kit.svg_doc(f"{title} ({iid}) | Palette: {palette}", elements)
            icons.append(
                dict(
                    id=iid,
                    title=title,
                    category="labware-assays"
                    if number in (18, 19)
                    else "clinical-medical",
                    source="figsmith_editorial",
                    license="CC0-1.0",
                    palette=palette,
                    colors=kit.palette_colors(palette),
                    tags=[context.replace("_", " "), name, batches[-1]["title"]],
                    brief=f"Show {name} in the context of {context.replace('_', ' ')}.",
                )
            )
    assert len(seen) == 500
    print(kit.write_shard(1, batches, svgs, prefix, 17))


if __name__ == "__main__":
    main()
