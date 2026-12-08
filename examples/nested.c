// Nested blocks and nested conditionals.
int x;
x = 1;
{
    int y;
    y = 2;
    if (x < y) {
        if (y > 1) {
            print(y);
        } else {
            print(x);
        }
    } else {
        print(0);
    }
}
