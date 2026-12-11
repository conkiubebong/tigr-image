// Check the PNG16 fixture's straight-alpha RGBA samples with Go image/png.
package main

import (
	"bytes"
	"encoding/binary"
	"encoding/hex"
	"fmt"
	"image/color"
	"image/png"
	"log"
	"os"
	"strconv"
	"strings"
)

func check(fields []string) error {
	data, err := hex.DecodeString(fields[1])
	if err != nil {
		return err
	}
	img, err := png.Decode(bytes.NewReader(data))
	if err != nil {
		return err
	}
	bounds := img.Bounds()
	if strconv.Itoa(bounds.Dx()) != fields[2] || strconv.Itoa(bounds.Dy()) != fields[3] {
		return fmt.Errorf("unexpected bounds %v", bounds)
	}
	var rgba []byte
	for y := bounds.Min.Y; y < bounds.Max.Y; y++ {
		for x := bounds.Min.X; x < bounds.Max.X; x++ {
			pixel := color.NRGBA64Model.Convert(img.At(x, y)).(color.NRGBA64)
			for _, sample := range []uint16{pixel.R, pixel.G, pixel.B, pixel.A} {
				rgba = binary.BigEndian.AppendUint16(rgba, sample)
			}
		}
	}
	if hex.EncodeToString(rgba) != fields[6] {
		return fmt.Errorf("RGBA16 differs from fixture")
	}
	return nil
}

func main() {
	if len(os.Args) != 2 {
		log.Fatal("usage: go run png16_reference.go REFERENCE.txt")
	}
	ref, err := os.ReadFile(os.Args[1])
	if err != nil {
		log.Fatal(err)
	}
	count := 0
	for _, line := range strings.Split(strings.TrimSpace(string(ref)), "\n") {
		fields := strings.Split(strings.TrimSuffix(line, "\r"), "|")
		if len(fields) != 8 || fields[7] != "16" || fields[2] == "0" {
			continue
		}
		if err := check(fields); err != nil {
			log.Fatalf("%s: %v", fields[0], err)
		}
		count++
	}
	if count != 14 {
		log.Fatalf("verified %d PNG16 vectors, want 14", count)
	}
	fmt.Printf("Go image/png: matched every RGBA16 sample in %d vectors\n", count)
}
