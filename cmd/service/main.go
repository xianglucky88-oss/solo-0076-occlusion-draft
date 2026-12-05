// Command service 读取检修工单 JSON，求最小拆卸代价方案，
// 输出结果 JSON，并把每个视角的图纸写成独立 SVG 文件。
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"

	"local/occlusion-draft/internal/service"
)

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "错误：", err)
		os.Exit(1)
	}
}

func run(args []string) error {
	fs := flag.NewFlagSet("service", flag.ContinueOnError)
	inPath := fs.String("in", "", "工单 JSON 路径（必填）")
	outPath := fs.String("out", "", "结果 JSON 输出路径（默认打印到标准输出）")
	draftDir := fs.String("drafts", "", "图纸 SVG 输出目录（可选）")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if *inPath == "" {
		return fmt.Errorf("请用 -in 指定工单 JSON")
	}

	raw, err := os.ReadFile(*inPath)
	if err != nil {
		return fmt.Errorf("读取工单失败：%w", err)
	}
	var in service.Input
	if err := json.Unmarshal(raw, &in); err != nil {
		return fmt.Errorf("工单 JSON 解析失败：%w", err)
	}
	plan, err := service.Solve(in)
	if err != nil {
		return err
	}

	body, err := json.MarshalIndent(plan, "", "  ")
	if err != nil {
		return err
	}
	if *outPath != "" {
		if err := os.WriteFile(*outPath, append(body, '\n'), 0o644); err != nil {
			return fmt.Errorf("写结果失败：%w", err)
		}
	} else {
		fmt.Println(string(body))
	}

	if *draftDir != "" {
		if err := os.MkdirAll(*draftDir, 0o755); err != nil {
			return fmt.Errorf("创建图纸目录失败：%w", err)
		}
		for _, d := range plan.Drafts {
			name := fmt.Sprintf("view-%s.svg", sanitize(d.View))
			if err := os.WriteFile(filepath.Join(*draftDir, name), []byte(d.SVG), 0o644); err != nil {
				return fmt.Errorf("写图纸失败：%w", err)
			}
		}
	}

	if !plan.Feasible {
		// 无解仍正常产出证据文件，但以退出码 2 提示调用方。
		os.Exit(2)
	}
	return nil
}

func sanitize(s string) string {
	out := make([]rune, 0, len(s))
	for _, r := range s {
		switch {
		case r >= 'a' && r <= 'z', r >= 'A' && r <= 'Z', r >= '0' && r <= '9', r == '-', r == '_':
			out = append(out, r)
		default:
			out = append(out, '_')
		}
	}
	return string(out)
}
