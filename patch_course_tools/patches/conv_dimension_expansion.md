##### Part 2: Output Dimensions Calculation

This part derives the **spatial output shape** (width, height, and channel depth) of an image feature map when passed through a 2D Convolutional layer ($\text{Conv2D}$).

###### 1. Breakdown of Mathematical Terms & Symbols

In CNN design, output dimension calculation is governed by four fundamental hyperparameters and input dimensions:

| Term / Symbol | Full Mathematical Name | Physical Meaning in the Network | Value in Problem 1 |
| :--- | :--- | :--- | :--- |
| **$W_{\text{in}}$**, **$H_{\text{in}}$** | **Input Width & Height** | The spatial width and height of the incoming image or activation tensor (in pixels). | $W_{\text{in}} = 256$, $H_{\text{in}} = 256$ |
| **$D_{\text{in}}$** | **Input Depth / Channels** | The number of feature maps or color channels in the input tensor (e.g., RGB = 3). | $D_{\text{in}} = 3$ |
| **$F$** | **Filter (Kernel) Spatial Size** | The spatial extent (width/height) of the sliding receptive field kernel. | $F = 3$ (meaning a $3 \times 3$ window) |
| **$S$** | **Stride** | The step size (number of pixels) the filter shifts across the input grid in each step. | $S = 1$ (moves 1 pixel at a time) |
| **$P$** | **Padding** | The number of zero-value pixel borders appended around the edges of the input grid. | $P = 0$ (no padding, "valid" convolution) |
| **$K$** | **Number of Filters** | The number of distinct learned kernels/feature extractors applied to the layer. | $K = 64$ |
| **$W_{\text{out}}$**, **$H_{\text{out}}$** | **Output Width & Height** | The resulting spatial resolution of each 2D output feature map. | Derived as **$254$** |
| **$D_{\text{out}}$** | **Output Depth** | The total number of output channels/feature slices. | Derived as **$64$** |

###### 2. Intuitive & Physical Meaning Behind the Formula

The general dimension formula is:
$$W_{\text{out}} = \left\lfloor \frac{W_{\text{in}} - F + 2P}{S} \right\rfloor + 1$$

- **Total Available Space ($W_{\text{in}} + 2P$):** When padding $P$ zeros on both edges, total effective width is $W_{\text{effective}} = W_{\text{in}} + 2P$. Here $P = 0$, so available space is $256$ pixels.
- **Spatial Range of the Filter ($W_{\text{effective}} - F$):** A filter of size $F$ occupies $F$ consecutive pixels simultaneously. To keep the filter completely inside the boundary without overhang, its starting point can only slide a total distance of $W_{\text{effective}} - F = 256 - 3 = 253$ pixels.
- **Dividing by Stride $S$:** Every shift moves $S$ pixels forward. The count of shifts is $(W_{\text{in}} - F + 2P) / S = 253 / 1 = 253$ shift steps.
- **The $+1$ Term:** The division counts how many shifts occur *after* initial placement. The $+1$ accounts for the initial top-left anchor position before any shift occurred.

###### 3. Step-by-Step Numerical Calculations

1. **Output Width ($W_{\text{out}}$):**
   - Leftmost position of filter center starts at pixel 2 (filter covers pixels 1, 2, 3).
   - Rightmost position of filter center ends at pixel 255 (filter covers pixels 254, 255, 256).
   - Moving with stride $S = 1$:
     $$W_{\text{out}} = \frac{W_{\text{in}} - F + 2P}{S} + 1 = \frac{256 - 3 + 0}{1} + 1 = 253 + 1 = 254$$

2. **Output Height ($H_{\text{out}}$):**
   $$H_{\text{out}} = \frac{H_{\text{in}} - F + 2P}{S} + 1 = \frac{256 - 3 + 0}{1} + 1 = 254$$

3. **Output Depth ($D_{\text{out}}$):**
   $$D_{\text{out}} = K = 64$$

$$\mathbf{\text{Final Output Shape: } 254 \times 254 \times 64}$$

*Key Takeaway:* Without padding ($P = 0$), a $3 \times 3$ convolution discards 1 pixel from each boundary (left, right, top, bottom), shrinking spatial resolution from $256 \times 256$ to $254 \times 254$, while expanding depth from $3$ (RGB) to $64$ learned feature channels.