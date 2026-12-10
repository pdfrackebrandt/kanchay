library(emo)
v <- nchar(emo::ji("smile"), type = "bytes")
cat(sprintf("bytes %.3f\n", v / 2), file = "res.txt")
