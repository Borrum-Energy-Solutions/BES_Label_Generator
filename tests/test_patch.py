from pathlib import Path
import tempfile
import unittest

from bes_labels.models import Project, Template, Label, Sheet
from bes_labels.layout import SheetLayout
from bes_labels.patch_csv import read_patch, categories, selected_rows, patch_template, paired_sheet, labels_from_patch
from bes_labels.render import fit_text

class PatchTests(unittest.TestCase):
    def test_section_and_optional_detail(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'cables.csv'
            p.write_text('source,destination,detail,purpose,category,status,notes\n'
                         'PP2-1,RACK SW 1,NAS,TRUNK,COPPER,PLANNED,\n'
                         'NAS ENO1,PP2-1,,TRUNK,COPPER,PLANNED,\n'
                         ',PP2-12,,SPARE,COPPER,UNASSIGNED,\n'
                         ',UPS01 INPUT,,POWER,POWER,PLANNED,\n', encoding='utf-8')
            rows=read_patch(p)
            self.assertEqual(categories(rows), ['COPPER','POWER'])
            template=patch_template(Template(),selected_rows(rows))
            labels=labels_from_patch(rows,template,'COPPER')
            self.assertEqual(len(labels),2)
            self.assertEqual([l.text for l in labels[0].lines],['PP2-1','RACK SW 1','NAS','TRUNK'])
            self.assertEqual([l.text for l in labels[1].lines],['NAS ENO1','PP2-1','','TRUNK'])
            self.assertEqual([len(fit_text(l,template)) for l in labels],[4,3])
            self.assertEqual([l.quantity for l in labels],[2,2])
            power=labels_from_patch(rows,template,'POWER')
            self.assertEqual(power[0].lines[0].text,'')
            self.assertEqual(len(power),1)

    def test_reuse_first_sheet_only(self):
        template=Template()
        sheet=paired_sheet()
        sheet.skip_cells=46
        label=Label.from_text(template,['Test'],4)
        grid=SheetLayout(Project(template,sheet,[label]))
        self.assertEqual((grid.columns,grid.rows,grid.page_count),(6,8,2))
        self.assertEqual([(x,y) for _,x,y in grid.placements(0)],[(132.95,229.7),(157.95,229.7)])
        self.assertEqual([(x,y) for _,x,y in grid.placements(1)],[(32.95,19.7),(57.95,19.7)])

    def test_invalid_first_sheet_offset(self):
        with self.assertRaisesRegex(ValueError,'smaller'):
            SheetLayout(Project(sheet=Sheet(skip_cells=56)))

    def test_long_barlow_text_not_taller_than_other_lines(self):
        t=patch_template(Template(),[])
        label=Label.from_text(t,['PROX3 ENP10S0','PP2-11','COROSYNC'])
        runs=fit_text(label,t)
        self.assertTrue(all(r.size==13 for r in runs))
        self.assertTrue(all(r.bounds[2] <= (t.width-t.padding)*72/25.4+1e-8 for r in runs))
