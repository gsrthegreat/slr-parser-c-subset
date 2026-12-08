// Loop with a compound body and left-associative subtraction.
int n;
int sum;
n = 5;
sum = 0;
while (n > 0) {
    sum = sum + n;
    n = n - 1;
}
print(sum);
