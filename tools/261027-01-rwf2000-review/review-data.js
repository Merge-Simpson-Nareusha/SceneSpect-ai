window.REVIEW_DATA = {
  "model": "R(2+1)D-18",
  "checkpoint": "261024-03-rwf2000-a100-training-report/best.pt",
  "checkpoint_stage": "fine_tune",
  "checkpoint_epoch": 4,
  "checkpoint_manifest_sha256": "6d496ad7d8454306543babc81196adae1d244873802ea12f404e0470905f6b5b",
  "source_manifest_sha256": "6d496ad7d8454306543babc81196adae1d244873802ea12f404e0470905f6b5b",
  "threshold": 0.5,
  "validation_total": 160,
  "evaluated": 160,
  "decode_failures": [],
  "group_split": {
    "seed": 42,
    "method": "StratifiedGroupKFold(n_splits=10, shuffle=True)",
    "group_key": "filename stem after removing trailing _<digits>.avi; global across class folders",
    "rows": 1600,
    "train_rows": 1441,
    "validation_rows": 159,
    "train_groups": 688,
    "validation_groups": 77,
    "group_overlap": 0,
    "validation_labels": {
      "non_violent": 80,
      "violent": 79
    }
  },
  "records": [
    {
      "path": "train/Train_Fight/0NWz-01A2yk_1.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.19833463430404663,
      "pred": 0,
      "category": "FN",
      "yolo_score": 0.0,
      "yolo_pred": 0,
      "media": "media/c9992355b98ac949122a.mp4"
    },
    {
      "path": "train/Train_Fight/7R1m3V8C30g_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.007023344747722149,
      "pred": 0,
      "category": "FN",
      "yolo_score": 2.2330925861994424,
      "yolo_pred": 1,
      "media": "media/603f485b628d32d9c4d3.mp4"
    },
    {
      "path": "train/Train_Fight/7R1m3V8C30g_1.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.027524475008249283,
      "pred": 0,
      "category": "FN",
      "yolo_score": 3.583446431209573,
      "yolo_pred": 1,
      "media": "media/92940ed97ea564c84865.mp4"
    },
    {
      "path": "train/Train_Fight/7R1m3V8C30g_2.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.03828752413392067,
      "pred": 0,
      "category": "FN",
      "yolo_score": 3.4203757842381797,
      "yolo_pred": 1,
      "media": "media/06241f867a4e90641644.mp4"
    },
    {
      "path": "train/Train_Fight/88ndrvAZpE8_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.28489941358566284,
      "pred": 0,
      "category": "FN",
      "yolo_score": 0.0,
      "yolo_pred": 0,
      "media": "media/013761dd988b6f55f6ef.mp4"
    },
    {
      "path": "train/Train_Fight/CBfRtxkO1bE_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.42921140789985657,
      "pred": 0,
      "category": "FN",
      "yolo_score": 0.0,
      "yolo_pred": 0,
      "media": "media/85748a93ebb9e1019072.mp4"
    },
    {
      "path": "train/Train_Fight/CBfRtxkO1bE_1.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.47370198369026184,
      "pred": 0,
      "category": "FN",
      "yolo_score": 1.4201033361977746,
      "yolo_pred": 1,
      "media": "media/d02e1b50d66a9b0b7a1e.mp4"
    },
    {
      "path": "train/Train_Fight/F7W6PQ3V3y8_1.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.4360661506652832,
      "pred": 0,
      "category": "FN",
      "yolo_score": 3.694238757960235,
      "yolo_pred": 1,
      "media": "media/f1f52b93b8b677e4f241.mp4"
    },
    {
      "path": "train/Train_Fight/FZDDNtcaBcw_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.056147631257772446,
      "pred": 0,
      "category": "FN",
      "yolo_score": 0.429252117705213,
      "yolo_pred": 0,
      "media": "media/a7887d41c52364818a04.mp4"
    },
    {
      "path": "train/Train_Fight/H1AzC-GyKto_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.08486126363277435,
      "pred": 0,
      "category": "FN",
      "yolo_score": 0.08241679009585558,
      "yolo_pred": 0,
      "media": "media/9881d8c59dc1226ce278.mp4"
    },
    {
      "path": "train/Train_Fight/Ile3EVQA_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.4215371906757355,
      "pred": 0,
      "category": "FN",
      "yolo_score": 1.5161938845133685,
      "yolo_pred": 1,
      "media": "media/4f0dbb9320edb90ac3ec.mp4"
    },
    {
      "path": "train/Train_Fight/ThiaJUQ8_3.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.38928771018981934,
      "pred": 0,
      "category": "FN",
      "yolo_score": 0.0,
      "yolo_pred": 0,
      "media": "media/940aff6e292fc8a33012.mp4"
    },
    {
      "path": "train/Train_Fight/VfDyc4ORBSI_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.12752625346183777,
      "pred": 0,
      "category": "FN",
      "yolo_score": 1.4781816800435383,
      "yolo_pred": 1,
      "media": "media/2b6ff16638d98c4828e0.mp4"
    },
    {
      "path": "train/Train_Fight/X6V5o-uCYF4_4.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.1765507608652115,
      "pred": 0,
      "category": "FN",
      "yolo_score": 2.3466551303863525,
      "yolo_pred": 1,
      "media": "media/144b06a94f0853b2367b.mp4"
    },
    {
      "path": "train/Train_Fight/eifiXLWYul8_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.3161180019378662,
      "pred": 0,
      "category": "FN",
      "yolo_score": 1.8308707882726496,
      "yolo_pred": 1,
      "media": "media/8495e0ce6255b852e0b1.mp4"
    },
    {
      "path": "train/Train_Fight/kOp57sQKMPY_0.avi",
      "label": 1,
      "label_name": "violent",
      "score": 2.0445861537154997e-06,
      "pred": 0,
      "category": "FN",
      "yolo_score": 2.3263763210716357,
      "yolo_pred": 1,
      "media": "media/16146767fbe1c07b5124.mp4"
    },
    {
      "path": "train/Train_Fight/qrWTk-2a13o_2.avi",
      "label": 1,
      "label_name": "violent",
      "score": 0.11329561471939087,
      "pred": 0,
      "category": "FN",
      "yolo_score": 0.3348197403201924,
      "yolo_pred": 0,
      "media": "media/eefad8f3621d930844aa.mp4"
    },
    {
      "path": "train/Train_NonFight/3kpviz7lAMY_0.avi",
      "label": 0,
      "label_name": "non_violent",
      "score": 0.998893678188324,
      "pred": 1,
      "category": "FP",
      "yolo_score": 0.0,
      "yolo_pred": 0,
      "media": "media/04f2c5c53d6925eb0488.mp4"
    },
    {
      "path": "train/Train_NonFight/GZWxDB1c_0.avi",
      "label": 0,
      "label_name": "non_violent",
      "score": 0.7062528133392334,
      "pred": 1,
      "category": "FP",
      "yolo_score": 0.0,
      "yolo_pred": 0,
      "media": "media/80429c1b438390617e6c.mp4"
    }
  ],
  "checkpoint_sha256": "6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf",
  "yolo_results_sha256": "6b76415ffd08066ae61f04f0de0f62dc72be37260a41a964873c9767ebe36c86",
  "device": "cpu",
  "category_counts": {
    "TP": 63,
    "FP": 2,
    "TN": 78,
    "FN": 17
  }
};
